"""Validate the model's selection of facts and management questions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

Question = Literal["drivers", "follow_up", "data_quality"]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    findings: list[int]
    questions: list[Question]

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.findings)) != len(self.findings):
            raise ValueError("Select distinct findings.")
        if len(set(self.questions)) != len(self.questions):
            raise ValueError("Select distinct questions.")
        return self


def validate(text: str, eligible: set[int]) -> Selection:
    selection = Selection.model_validate_json(text)
    if len(selection.findings) != min(3, len(eligible)):
        raise ValueError("Select up to three changes, or all if fewer exist.")
    if not set(selection.findings) <= eligible:
        raise ValueError("Use only eligible finding IDs.")
    if not 1 <= len(selection.questions) <= 3:
        raise ValueError("Select one to three approved questions.")
    return selection
