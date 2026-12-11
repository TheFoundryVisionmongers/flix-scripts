from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.updated_panel_metadata_dto_metadata import UpdatedPanelMetadataDtoMetadata





T = TypeVar("T", bound="UpdatedPanelMetadataDto")



@_attrs_define
class UpdatedPanelMetadataDto:
    """ 
        Attributes:
            panel_id (int):
            panel_uid (int):
            metadata (UpdatedPanelMetadataDtoMetadata): Arbitrary key-value metadata for the panel. Example:
                {'ftrack:sequence_id': '9402'}.
     """

    panel_id: int
    panel_uid: int
    metadata: UpdatedPanelMetadataDtoMetadata
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.updated_panel_metadata_dto_metadata import UpdatedPanelMetadataDtoMetadata # noqa: PLC0415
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
        from ..models.updated_panel_metadata_dto_metadata import UpdatedPanelMetadataDtoMetadata # noqa: PLC0415
        d = dict(src_dict)
        panel_id = d.pop("panelId")

        panel_uid = d.pop("panelUid")

        metadata = UpdatedPanelMetadataDtoMetadata.from_dict(d.pop("metadata"))




        updated_panel_metadata_dto = cls(
            panel_id=panel_id,
            panel_uid=panel_uid,
            metadata=metadata,
        )


        updated_panel_metadata_dto.additional_properties = d
        return updated_panel_metadata_dto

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
