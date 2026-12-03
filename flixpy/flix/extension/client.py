"""The implementation of a General Remote Client API client."""

from __future__ import annotations

import asyncio
import logging
import warnings
import weakref
from collections.abc import AsyncIterable, AsyncIterator, Iterable, Mapping
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

import httpx2 as httpx
import socketio

from ..lib import errors
from . import extension_api, types
from .extension_api import models
from .extension_api import types as api_types

if TYPE_CHECKING:
    from types import TracebackType

logger = logging.getLogger(__name__)

__all__ = [
    "Extension",
]

BASE_URL = "http://localhost:3000"

T = TypeVar("T")
U = TypeVar("U")


def _assert_ok(resp: api_types.Response[U]) -> None:
    if resp.status_code < HTTPStatus.OK or resp.status_code >= HTTPStatus.MULTIPLE_CHOICES:
        raise errors.FlixHTTPError(resp.status_code, resp.content.decode())


def _assert_response(expect: type[T], resp: api_types.Response[U]) -> T:
    _assert_ok(resp)

    if resp.parsed is not None:
        return cast("T", resp.parsed)

    raise errors.FlixError(f"expected response type {expect}, got: {resp.content!r}")


def _query_ids(ids: Iterable[int] | None) -> str | api_types.Unset:
    if ids is None:
        return api_types.UNSET

    return ",".join(map(str, ids)) or api_types.UNSET


def _query_range(panel_range: tuple[int, int] | None) -> str | api_types.Unset:
    if panel_range is None:
        return api_types.UNSET
    start, end = panel_range
    return f"{start},{end}"


_ET_co = TypeVar("_ET_co", bound=types.Event, covariant=True)


class EventQueue(AsyncIterable[_ET_co]):
    """An EventQueue listens for events of one or more given types.

    Events can be read from a queue by iterating over the object using async for.
    If you need to ensure that the queue has started listening for events before
    performing some action, you can use it as a context manager using the async with statement::

        async with extension.events(
            ActionEvent
        ) as events:
            # now we are already listening for events,
            # so we won't miss any action events from the import
            await extension.import_panels(
                ["/path/to/image.png"]
            )

            async for action_event in events:
                print("Got event:", action_event)
    """

    def __init__(self, ext: Extension, *event_types: type[_ET_co]) -> None:
        self._ext = ext
        self._queue: asyncio.Queue[types.Event] = asyncio.Queue()
        self._event_types = event_types

        self._done = asyncio.Future[None]()
        self._ext.register_queue(self)

    def put(self, event: types.Event) -> None:
        if not self._done.done():
            self._queue.put_nowait(event)

    def close(self) -> None:
        if not self._done.done():
            self._ext.unregister_queue(self)
            self._done.set_result(None)
            self._queue = asyncio.Queue()

    async def __aenter__(self) -> EventQueue[_ET_co]:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    async def __aiter__(self) -> AsyncIterator[_ET_co]:
        # helper to create a Task[None] from a Queue.get() coroutine
        # so we can pass [Task[None], Future[None]] to asyncio.wait
        # instead of [Task[Event], Future[None]], as mypy complains otherwise
        async def _read_into(dst: asyncio.Future[types.Event]) -> None:
            dst.set_result(await self._queue.get())

        while not self._done.done():
            event_future = asyncio.Future[types.Event]()
            get_task = asyncio.ensure_future(_read_into(event_future))

            # let cancellations propagate to the caller
            try:
                await asyncio.wait([self._done, get_task], return_when=asyncio.FIRST_COMPLETED)
            finally:
                # avoid leaking the task if _done completed;
                # this is a no-op if it was get_task that completed
                get_task.cancel()

            # at this point, either _done or get_task completed,
            # and the wait() was *not* cancelled externally.
            # if _done did not complete, then get_task must have
            # completed and populated event_future.
            if (
                not self._done.done()
                and (event := event_future.result())
                and isinstance(event, self._event_types)
            ):
                yield event


class Extension:
    """Provides functions for communicating with the Flix Client from remote extensions.

    The class is best used as a context manager in a with statement:

    ```py
    with Extension(
        name="My Extension",
        client_uid="97c8fd5d-c1f8-4561-9268-8701b5fa48d4",
    ) as extension:
        await extension.import_panels(
            ["/path/to/image.png"]
        )
    ```

    If you need a long-lived object, however, you can use the object as-is,
    as long as you remember to call close when you're done:

    ```python
    extension = Extension(
        name="My Extension",
        client_uid="97c8fd5d-c1f8-4561-9268-8701b5fa48d4",
    )
    await extension.import_panels(
        ["/path/to/image.png"]
    )
    await extension.close()
    ```
    """

    def __init__(  # noqa: PLR0917
        self,
        name: str,
        client_uid: str,
        log_paths: list[str] | None = None,
        version: str | None = None,
        base_url: str = BASE_URL,
        actions: list[types.ActionRegistration] | None = None,
        icon_svg: str | None = None,
        short_name: str | None = None,
    ) -> None:
        """Initialise an Extension.

        Args:
            name: The name of the extension
            client_uid: A unique ID for the extension; should remain unchanged for a given extension
            log_paths: List of paths to the extension's log files
            version: An optional version string for the extension
            base_url: The URL to use to connect to the Flix Client, if something other than
                the standard Flix Client port on localhost
            actions: Actions to register with the Flix Client when the extension registers.
            icon_svg: An SVG icon shown by default for the extension's actions in the UI.
            short_name: A short name for the extension, used in the context menu.

        """
        self.name = name
        self.client_uid = client_uid
        self.version = version
        self.base_url = base_url
        self.log_paths = log_paths
        self.actions = actions or []
        self.icon_svg = icon_svg
        self.short_name = short_name
        self.panel_browser_status = types.PanelBrowserStatus()
        self.project = types.ProjectDetails()
        self._online = False

        self._client = extension_api.Client(base_url=self.base_url)
        self._registered_client: extension_api.AuthenticatedClient | None = None
        self.sio = socketio.AsyncClient()
        self._register_events()
        self._queues = weakref.WeakSet[EventQueue[types.Event]]()
        self._connection_task: asyncio.Task[None] | None = None
        self._pending_actions: list[types.ActionRegistration] | None = None

    def _reset_status(self) -> None:
        self.online = False
        self.panel_browser_status = types.PanelBrowserStatus()
        self.project = types.ProjectDetails()

    async def _update_status(self) -> None:
        try:
            self.panel_browser_status = await self.get_status()
            self.project = await self.get_project_details()

            # update the client actions if any were set while the extension was disconnected
            if self._pending_actions is not None:
                await self.set_actions(self._pending_actions)
        except (errors.FlixError, httpx.HTTPError) as e:
            logger.warning("couldn't update Flix Client status on connect: %s", e)

    def _register_events(self) -> None:
        self.sio.on("message", self._on_message)
        self.sio.on("connect", self._on_connect)
        self.sio.on("disconnect", self._on_disconnect)
        self.sio.on("unauthorised", self._on_unauthorized)

    @property
    def online(self) -> bool:
        return self._online

    @online.setter
    def online(self, value: bool) -> None:
        if value != self._online:
            self._online = value
            self._broadcast_event(types.ConnectionEvent(self._online))

    @property
    def status(self) -> types.Status:
        status = types.Status(0)

        if self.online:
            status |= types.Status.ONLINE
        if self.project.sequence_revision is None:
            status |= types.Status.NO_REVISION
        if not self.panel_browser_status.can_create:
            status |= types.Status.NO_PERMISSION
        if len(self.panel_browser_status.revision_status.selected_panels) > 1:
            status |= types.Status.MULTIPLE_PANELS_SELECTED

        ready = types.Status.ONLINE
        not_ready = types.Status.NO_PERMISSION | types.Status.NO_REVISION
        if (status & ready) > 0 and (status & not_ready) == 0:
            status |= types.Status.READY_TO_SEND

        return status

    @property
    def selected_panels(self) -> list[types.PanelSelection]:
        if self.online and self.project.sequence_revision:
            return self.panel_browser_status.revision_status.panel_selection
        return []

    async def _on_connect(self) -> None:
        logger.info("connected to Flix Client, subscribing to events")
        events = models.SubscribeRequest(
            event_types=[
                types.ClientEventType.STATUS,
                types.ClientEventType.PROJECT,
                types.ClientEventType.ACTION,
                types.ClientEventType.OPEN,
                types.ClientEventType.PANEL_METADATA_UPDATE,
                types.ClientEventType.PROJECT_METADATA_UPDATE,
            ],
        )

        # skip the online check when emitting the subscriptions after the initial connection
        await self.sio.emit("subscribe", data=events.to_dict())

    async def _on_disconnect(self) -> None:
        logger.warning("disconnected from Flix Client")
        self._reset_status()

    async def _on_unauthorized(self) -> None:
        logger.warning("extension is unauthorised, attempting to re-register")
        self._reset_status()
        # connect in background
        self.register()

    async def _on_message(self, event_data: dict[str, Any]) -> None:
        if not self.online:
            # set online here rather than in _on_connect,
            # since we still get a connect event if unauthorised
            self.online = True
            await self._update_status()

        try:
            event = types.ClientEvent.parse_event(event_data)
        except ValueError as e:
            logger.warning("dropping unsupported event: %s (%s)", event_data, e)
            return

        logger.debug("got %s event: %s", type(event).__name__, event)

        if isinstance(event, types.StatusEvent):
            self.panel_browser_status = event
        elif isinstance(event, types.ProjectEvent):
            self.project = event

        self._broadcast_event(event)

    def _broadcast_event(self, event: types.Event) -> None:
        for queue in self._queues:
            queue.put(event)

    def events(self, *event_types: type[_ET_co]) -> EventQueue[_ET_co]:
        """Create an EventQueue that listens to events of the given type(s)."""
        return EventQueue(self, *event_types)

    def register_queue(self, queue: EventQueue[types.Event]) -> None:
        """Instruct this Extension instance to forward events to the given queue.

        This method should not generally be called manually.
        """
        self._queues.add(queue)

    def unregister_queue(self, queue: EventQueue[types.Event]) -> None:
        """Instruct this Extension instance to stop forwarding events to the given queue.

        This method should not generally be called manually.
        """
        self._queues.discard(queue)

    async def _try_connect(self) -> None:
        if self.online:
            return

        await self.sio.disconnect()
        self._registered_client = None
        while True:
            try:
                registered_client = await self._get_registered_client()
            except (errors.FlixError, httpx.HTTPError):
                logger.debug("could not connect to client, waiting 10 seconds before retrying...")
                await asyncio.sleep(10)
                continue

            break

        await self._update_status()
        await self.sio.connect(self.base_url, auth={"token": registered_client.token})

    def register(self) -> asyncio.Task[None]:
        """Establish a connection to the Flix Client.

        This method will register the extension with the Flix Client and start listening
        for websocket events. When using the Extension instance as a context method
        (using the with statement), this method does not need to be called explicitly.

        If already connected to the Flix Client, this method is a no-op.

        This method will return immediately and attempt to connect to the Flix Client
        in the background.

        Returns:
            A [Task][asyncio.Task] object that completes when a successful connection
                has been established. It can be awaited to ensure that the registration
                succeeded before proceeding.
        """
        if self._connection_task:
            return self._connection_task

        def _clear_task(_: asyncio.Task[None]) -> None:
            self._connection_task = None

        self._connection_task = asyncio.create_task(self._try_connect())
        self._connection_task.add_done_callback(_clear_task)
        return self._connection_task

    async def _get_registered_client(self) -> extension_api.AuthenticatedClient:
        if self._registered_client is not None:
            return self._registered_client

        from .extension_api.api.api_registration import registration_controller_register_client

        # tegister the pending action list, if set_actions was called before registration
        actions = self._pending_actions or self.actions

        resp = _assert_response(
            models.RegistrationResponse,
            await registration_controller_register_client.asyncio_detailed(
                client=self._client,
                body=models.RegistrationRequest(
                    name=self.name,
                    client_uid=self.client_uid,
                    version=self.version or api_types.UNSET,
                    log_paths=self.log_paths or api_types.UNSET,
                    actions=[action.to_model() for action in actions]
                    if self.actions
                    else api_types.UNSET,
                    icon_svg=self.icon_svg or api_types.UNSET,
                    short_name=self.short_name or api_types.UNSET,
                ),
            ),
        )

        # clear any pending actions now that we've updated the action list during registration
        self._pending_actions = None

        self._registered_client = extension_api.AuthenticatedClient(self.base_url, resp.token)
        return self._registered_client

    async def health_check(self) -> None:
        """Check if the Flix Client is currently running and accepting remote API requests.

        Raises:
            errors.FlixError: If the client is not running
        """
        from .extension_api.api.health_check import health_check_controller_health_check

        try:
            resp = await health_check_controller_health_check.asyncio_detailed(client=self._client)
            if resp.status_code != HTTPStatus.OK:
                raise errors.FlixHTTPError(resp.status_code, resp.content.decode())
        except httpx.HTTPError as e:
            raise errors.FlixError("error when attempting to connect to the Flix Client") from e

    async def get_registered_extensions(self) -> list[models.RegistrationDetails]:
        """Get a list of extensions currently registered with the Flix Client."""
        from .extension_api.api.api_registration import registration_controller_get_all

        return _assert_response(
            list[models.RegistrationDetails],
            await registration_controller_get_all.asyncio_detailed(
                client=await self._get_registered_client()
            ),
        )

    async def get_project_details(self) -> types.ProjectDetails:
        """Get details about the currently open show, episode, sequence and/or sequence revision.

        Returns:
            An object containing information about the currently open project.
        """
        from .extension_api.api.project_details import project_controller_get

        resp = _assert_response(
            models.ProjectDetailsDto,
            await project_controller_get.asyncio_detailed(
                client=await self._get_registered_client()
            ),
        )

        return types.ProjectDetails.from_model(resp)

    async def get_status(self) -> types.PanelBrowserStatus:
        """Get details about the current status of the Flix Client.

        Returns:
            An object containing information about the current Flix Client status.
        """
        from .extension_api.api.status import status_controller_get

        resp = _assert_response(
            models.StatusResponse,
            await status_controller_get.asyncio_detailed(
                client=await self._get_registered_client()
            ),
        )

        return types.PanelBrowserStatus.from_model(resp)

    async def get_current_versions(self) -> types.VersionResponse:
        """Get details about the current status of the Flix Client.

        Returns:
            An object containing information about the current Flix Client status.
        """
        from .extension_api.api.info import info_controller_get

        resp = _assert_response(
            models.InfoResponse,
            await info_controller_get.asyncio_detailed(client=await self._get_registered_client()),
        )

        return types.VersionResponse.from_model(resp)

    async def import_panels(  # noqa: PLR0917
        self,
        paths: list[str],
        origin: str,
        source_file: types.SourceFile | None = None,
        start_index: int | None = None,
        replace_panels: bool = False,
        skip_panel_reuse: bool | None = None,
    ) -> types.PanelRequestResponse:
        """Instructs the Flix Client to import the given files as panel revisions.

        Args:
            paths: A list of absolute paths to files to import.
            origin: The name of the application that the panels originate from.
            source_file: The file to use as the source file for the imported panels.
            start_index: If specified, panels will be inserted at the given index.
                instead of the currently selected panel index.
            replace_panels: If True, version up existing panels instead of inserting new ones.
            skip_panel_reuse: If set, will ignore the "Disable Panel Reuse" preference in the
                Flix Client. When True, will always import panels as new panels.
                When False, will always check for existing panels to reuse.
        """
        from .extension_api.api.panel_management import (
            panel_controller_create,
            panel_controller_update,
        )

        body = models.BulkPanelRequest(
            paths=paths,
            origin=origin,
            source_file=models.PanelRequestSourceFile(
                path=source_file.path,
                preview_mode=source_file.preview_mode,
                source_file_type=source_file.source_file_type,
            )
            if source_file is not None
            else api_types.UNSET,
            start_index=start_index if start_index is not None else api_types.UNSET,
            skip_panel_reuse=skip_panel_reuse if skip_panel_reuse is not None else api_types.UNSET,
        )

        if not replace_panels:
            response = _assert_response(
                models.PanelRequestResponse,
                await panel_controller_create.asyncio_detailed(
                    client=await self._get_registered_client(), body=body
                ),
            )
        else:
            response = _assert_response(
                models.PanelRequestResponse,
                await panel_controller_update.asyncio_detailed(
                    client=await self._get_registered_client(), body=body
                ),
            )

        return types.PanelRequestResponse.from_dict(response)

    async def download(
        self,
        asset_id: int,
        asset_type: types.AssetType,
        target_folder: str,
    ) -> types.DownloadResponse:
        """Instruct the Flix Client to download an asset to a local directory.

        Args:
            asset_id: The ID of the asset to download.
            asset_type: The type of asset (media object) to download.
            target_folder: The directory to download the asset to.

        Returns:
            Information about the downloaded file.
        """
        from .extension_api.api.media_object_download import (
            download_controller_download_media_object,
        )

        resp = _assert_response(
            models.DownloadResponse,
            await download_controller_download_media_object.asyncio_detailed(
                client=await self._get_registered_client(),
                body=models.DownloadRequest(
                    asset_id=asset_id,
                    asset_type=asset_type,
                    target_folder=target_folder,
                ),
            ),
        )

        return types.DownloadResponse.from_dict(resp)

    async def set_actions(
        self,
        actions: list[types.ActionRegistration],
    ) -> list[types.ActionRegistration]:
        """Update the list of custom actions registered for this extension.

        Requires Flix 9 or later.

        Args:
            actions: The full list of actions this extension should have registered.
                This replaces any previously registered actions.

        Returns:
            The actions as registered by the Flix Client.
        """
        from .extension_api.api.api_registration import (
            registration_controller_set_client_actions,
        )

        # cache the requested actions in a pending list in case the action update request fails
        self._pending_actions = actions

        resp = _assert_response(
            models.ActionsUpdateResponse,
            await registration_controller_set_client_actions.asyncio_detailed(
                client=await self._get_registered_client(),
                body=models.ActionsUpdateRequest(
                    actions=[action.to_model() for action in actions],
                ),
            ),
        )

        # keep the stored actions in step, so that re-registering uses the latest list
        self.actions = [types.ActionRegistration.from_dict(action) for action in resp.actions]
        self._pending_actions = None
        return self.actions

    async def get_panels(
        self,
        *,
        selected: bool | None = None,
        panel_ids: Iterable[int] | None = None,
        panel_range: tuple[int, int] | None = None,
    ) -> list[types.PanelRevisionDetails]:
        """Get panels from the sequence revision currently open in the Panel Browser.

        With no arguments, all panels in the sequence revision are returned. The filters
        can be combined; a panel must match every filter given to be returned.

        Requires Flix 9 or later.

        Args:
            selected: If True, only return the currently selected panels.
            panel_ids: If given, only return panels with these IDs.
            panel_range: If given as `(start, end)`, only return panels placed between the
                `start`th and `end`th panels (inclusive, 1-based).

        Returns:
            The panel revisions that match the filters.
        """
        from .extension_api.api.panel_management import panel_controller_get

        resp = _assert_response(
            models.PanelDetailsResponse,
            await panel_controller_get.asyncio_detailed(
                client=await self._get_registered_client(),
                selected=selected,
                range_=_query_range(panel_range),
                panel_ids=_query_ids(panel_ids),
            ),
        )

        return [types.PanelRevisionDetails.from_dict(panel) for panel in resp.panels]

    async def update_panel_metadata(
        self,
        metadata: Mapping[str, str | None],
        *,
        selected: bool | None = None,
        panel_ids: Iterable[int] | None = None,
        panel_range: tuple[int, int] | None = None,
    ) -> list[types.PanelMetadataUpdate]:
        """Update metadata associated with panels in the current sequence revision.

        Adds new keys, updates the value for existing keys, removes keys set to None and leaves any
        other keys unchanged. Recommendation: Use namespaced keys (for example,
        `com.example.extension:status`) to avoid conflicts with other extensions.

        Requires Flix 9 or later.

        Args:
            metadata: The key-value pairs to set on each matching panel. A value of None
                deletes that key.
            selected: If True, only update the currently selected panels.
            panel_ids: If given, only update panels with these IDs.
            panel_range: If given as `(start, end)`, only update panels placed between the
                `start`th and `end`th panels (inclusive, 1-based).

        Returns:
            The metadata of each panel after the update.
        """
        from .extension_api.api.panel_management import panel_controller_update_metadata

        resp = _assert_response(
            models.PanelUpdateMetadataResponse,
            await panel_controller_update_metadata.asyncio_detailed(
                client=await self._get_registered_client(),
                body=models.PanelUpdateMetadataRequest(
                    metadata=models.PanelUpdateMetadataRequestMetadata.from_dict(dict(metadata)),
                ),
                selected=selected,
                range_=_query_range(panel_range),
                panel_ids=_query_ids(panel_ids),
            ),
        )

        return [types.PanelMetadataUpdate.from_model(result) for result in resp.results]

    async def _emit_socket_message(self, event: str, data: dict[str, Any]) -> None:
        if not self.online:
            raise errors.FlixError("extension is not connected to the Flix Client")

        await self.sio.emit(event, data)

    async def track_panel(self, *, show_id: int, sequence_id: int, panel_id: int) -> None:
        """Mark a panel as open in this extension.

        The request is sent as a `trackPanel` message over the websocket connection,
        so the extension must be connected to the Flix Client.

        Raises:
            errors.FlixError: If the extension is not connected to the Flix Client.
        """
        await self._emit_socket_message(
            "trackPanel",
            models.PanelTrackRequest(
                show_id=show_id,
                sequence_id=sequence_id,
                panel_id=panel_id,
            ).to_dict(),
        )

    async def untrack_panel(self, *, show_id: int, sequence_id: int, panel_id: int) -> None:
        """Mark a panel as no longer open in this extension.

        The request is sent as an `untrackPanel` message over the websocket connection,
        so the extension must be connected to the Flix Client.

        Raises:
            errors.FlixError: If the extension is not connected to the Flix Client.
        """
        await self._emit_socket_message(
            "untrackPanel",
            models.PanelTrackRequest(
                show_id=show_id,
                sequence_id=sequence_id,
                panel_id=panel_id,
            ).to_dict(),
        )

    async def get_project_metadata(self) -> types.ProjectMetadata:
        """Get the custom metadata of the show, episode, sequence and sequence revision.

        Requires Flix 9 or later.
        """
        from .extension_api.api.project_metadata import project_metadata_controller_get

        resp = _assert_response(
            models.ProjectDetailsMetadataDto,
            await project_metadata_controller_get.asyncio_detailed(
                client=await self._get_registered_client(),
            ),
        )

        return types.ProjectMetadata.from_model(resp)

    async def update_project_metadata(self, metadata: types.ProjectMetadata) -> None:
        """Merge custom metadata into the entities in the currently open project.

        Only entities whose field in `metadata` is not None are updated, and only the keys
        provided are changed. A key set to None is deleted. The entities must exist in the
        current project context.

        Requires Flix 9 or later.

        Args:
            metadata: The metadata to merge into the current project.
        """
        from .extension_api.api.project_metadata import (
            project_metadata_controller_update_metadata,
        )

        resp = await project_metadata_controller_update_metadata.asyncio_detailed(
            client=await self._get_registered_client(),
            body=metadata.to_model(),
        )
        _assert_ok(resp)

    async def _aclose(self) -> None:
        # convert set to list to avoid modifying set while iterating over it
        for queue in list(self._queues):
            queue.close()
        await self.sio.disconnect()

    async def aclose(self) -> None:
        """Closes the underlying HTTP and websocket clients."""
        await self._aclose()
        await self._client.get_async_httpx_client().aclose()
        if self._registered_client is not None:
            await self._registered_client.get_async_httpx_client().aclose()

    async def close(self) -> None:
        """Deprecated. Use [aclose][flix.Extension.aclose]."""
        warnings.warn("Use Extension.aclose()", DeprecationWarning, stacklevel=1)
        await self.aclose()

    async def __aenter__(self) -> Self:
        await self._client.__aenter__()
        await self.register()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self._aclose()
        await self._client.__aexit__(exc_type, exc_val, exc_tb)
        if self._registered_client is not None:
            await self._registered_client.__aexit__(exc_type, exc_val, exc_tb)
