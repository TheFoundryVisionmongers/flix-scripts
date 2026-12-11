from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset







T = TypeVar("T", bound="PanelTrackRequest")



@_attrs_define
class PanelTrackRequest:
    """ 
        Attributes:
            show_id (int): The ID of the show the tracked panel belongs to. Example: 1.
            sequence_id (int): The ID of the sequence the tracked panel belongs to. Example: 12.
            panel_id (int): The local ID of the panel that is being tracked. Default: 0. Example: 1234.
            panel_uid (int): The global ID of the panel that is being tracked. Default: 0. Example: 1234.
     """

    show_id: int
    sequence_id: int
    panel_id: int = 0
    panel_uid: int = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        show_id = self.show_id

        sequence_id = self.sequence_id

        panel_id = self.panel_id

        panel_uid = self.panel_uid


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "showId": show_id,
            "sequenceId": sequence_id,
            "panelId": panel_id,
            "panelUid": panel_uid,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        show_id = d.pop("showId")

        sequence_id = d.pop("sequenceId")

        panel_id = d.pop("panelId")

        panel_uid = d.pop("panelUid")

        panel_track_request = cls(
            show_id=show_id,
            sequence_id=sequence_id,
            panel_id=panel_id,
            panel_uid=panel_uid,
        )


        panel_track_request.additional_properties = d
        return panel_track_request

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
