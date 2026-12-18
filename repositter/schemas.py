"""Typed outputs for RepoSitter, validated by the OpenMinion runtime."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class TriageReport(BaseModel):
    """One classified issue or pull request."""

    item_number: int = Field(description="The GitHub issue or PR number")
    item_kind: Literal["issue", "pull_request"]
    title: str
    category: Literal["bug", "feature", "question", "docs", "other"] = Field(
        description="bug = broken behaviour, feature = new capability request, "
        "question = asking how something works, docs = documentation problem, "
        "other = anything else"
    )
    priority: Literal["critical", "high", "medium", "low"]
    summary: str = Field(description="Two or three sentences: what it is, why it matters, any blocker")
    suggested_labels: list[str] = Field(
        description="Labels from the rubric vocabulary only: bug, enhancement, "
        "question, documentation, needs info, good first issue, help wanted, "
        "duplicate, wontfix"
    )
    suggested_next_action: str = Field(description="One concrete next step for a maintainer")

    @field_validator("item_number")
    @classmethod
    def _number_not_negative(cls, value):
        # Zero is the chat classify placeholder; negative is drift.
        if isinstance(value, bool) or value < 0:
            raise ValueError("item_number must not be negative")
        return value

    @field_validator("title", "summary", "suggested_next_action")
    @classmethod
    def _text_present(cls, value):
        value = " ".join(str(value).split())
        if not value:
            raise ValueError("text fields must not be empty")
        return value

    @field_validator("suggested_labels")
    @classmethod
    def _labels_clean(cls, value):
        labels = []
        for label in value or []:
            label = " ".join(str(label).split())
            if label and label not in labels:
                labels.append(label)
        return labels


class ScanReport(BaseModel):
    """Result of comparing freshly fetched items against agent memory."""

    fetched_count: int = Field(description="How many open items the fetch returned")
    new_item_numbers: list[int] = Field(description="Fetched items with no triage record in memory")
    already_triaged_numbers: list[int] = Field(
        description="Fetched items that already have a triage record in memory"
    )
    notes: str = Field(description="One or two sentences on what the scan found")

    @field_validator("fetched_count")
    @classmethod
    def _count_not_negative(cls, value):
        if isinstance(value, bool) or value < 0:
            raise ValueError("fetched_count must not be negative")
        return value

    @field_validator("new_item_numbers", "already_triaged_numbers")
    @classmethod
    def _numbers_unique_positive(cls, value):
        numbers = list(value or [])
        if any(isinstance(n, bool) or n <= 0 for n in numbers):
            raise ValueError("item numbers must be positive")
        if len(numbers) != len(set(numbers)):
            raise ValueError("item numbers must not repeat")
        return numbers

    @model_validator(mode="after")
    def _sets_disjoint(self):
        # An item cannot be both new and already triaged: accepting
        # the overlap would classify it and skip it in one run.
        overlap = set(self.new_item_numbers) & set(
            self.already_triaged_numbers)
        if overlap:
            raise ValueError(
                f"items both new and already triaged: {sorted(overlap)}")
        return self
