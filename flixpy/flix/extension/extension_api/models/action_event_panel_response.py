from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..types import UNSET, Unset
from typing import cast

if TYPE_CHECKING:
  from ..models.action_event_panel_response_metadata import ActionEventPanelResponseMetadata





T = TypeVar("T", bound="ActionEventPanelResponse")



@_attrs_define
class ActionEventPanelResponse:
    """ 
        Attributes:
            panel_id (int):
            panel_revision (int):
            path (str):
            panel_uid (int | Unset):
            panel_revision_uid (int | Unset):
            metadata (ActionEventPanelResponseMetadata | Unset): Arbitrary key-value metadata for the panel. Example:
                {'ftrack:sequence_id': 9402}.
     """

    panel_id: int
    panel_revision: int
    path: str
    panel_uid: int | Unset = UNSET
    panel_revision_uid: int | Unset = UNSET
    metadata: ActionEventPanelResponseMetadata | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.action_event_panel_response_metadata import ActionEventPanelResponseMetadata # noqa: PLC0415
        panel_id = self.panel_id

        panel_revision = self.panel_revision

        path = self.path

        panel_uid = self.panel_uid

        panel_revision_uid = self.panel_revision_uid

        metadata: dict[str, Any] | Unset = UNSET
        if not isinstance(self.metadata, Unset):
            metadata = self.metadata.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "panelId": panel_id,
            "panelRevision": panel_revision,
            "path": path,
        })
        if panel_uid is not UNSET:
            field_dict["panelUid"] = panel_uid
        if panel_revision_uid is not UNSET:
            field_dict["panelRevisionUid"] = panel_revision_uid
        if metadata is not UNSET:
            field_dict["metadata"] = metadata

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.action_event_panel_response_metadata import ActionEventPanelResponseMetadata # noqa: PLC0415
        d = dict(src_dict)
        panel_id = d.pop("panelId")

        panel_revision = d.pop("panelRevision")

        path = d.pop("path")

        panel_uid = d.pop("panelUid", UNSET)

        panel_revision_uid = d.pop("panelRevisionUid", UNSET)

        _metadata = d.pop("metadata", UNSET)
        metadata: ActionEventPanelResponseMetadata | Unset
        if isinstance(_metadata,  Unset) or _metadata is None:
            metadata = UNSET
        else:
            metadata = ActionEventPanelResponseMetadata.from_dict(_metadata)




        action_event_panel_response = cls(
            panel_id=panel_id,
            panel_revision=panel_revision,
            path=path,
            panel_uid=panel_uid,
            panel_revision_uid=panel_revision_uid,
            metadata=metadata,
        )


        action_event_panel_response.additional_properties = d
        return action_event_panel_response

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
