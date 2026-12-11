from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.panel_update_metadata_response_item_metadata import PanelUpdateMetadataResponseItemMetadata





T = TypeVar("T", bound="PanelUpdateMetadataResponseItem")



@_attrs_define
class PanelUpdateMetadataResponseItem:
    """ 
        Attributes:
            panel_id (int): The local panel ID against which this metadata item is associated.
            panel_uid (int): The global panel ID against which this metadata item is associated.
            metadata (PanelUpdateMetadataResponseItemMetadata): Arbitrary key-value metadata to merge into the entity. Each
                value must be a string, or `null` to delete that key.

                **Note:** Keys in this dictionary are **case-sensitive**.

                Best practice: Use namespaced keys to avoid conflicts with other extensions (e.g., `vendor.plugin:key`).
                Example: {'com.myextension:status': 'inprogress', 'com.myextension:tag': None}.
     """

    panel_id: int
    panel_uid: int
    metadata: PanelUpdateMetadataResponseItemMetadata
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.panel_update_metadata_response_item_metadata import PanelUpdateMetadataResponseItemMetadata # noqa: PLC0415
        panel_id = self.panel_id

        panel_uid = self.panel_uid

        metadata = self.metadata.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "panelId": panel_id,
            "panelUid": panel_uid,
            "metadata": metadata,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.panel_update_metadata_response_item_metadata import PanelUpdateMetadataResponseItemMetadata # noqa: PLC0415
        d = dict(src_dict)
        panel_id = d.pop("panelId")

        panel_uid = d.pop("panelUid")

        metadata = PanelUpdateMetadataResponseItemMetadata.from_dict(d.pop("metadata"))




        panel_update_metadata_response_item = cls(
            panel_id=panel_id,
            panel_uid=panel_uid,
            metadata=metadata,
        )


        panel_update_metadata_response_item.additional_properties = d
        return panel_update_metadata_response_item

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
