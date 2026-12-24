"""Validated request and response models for the LINK API."""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator


class NodeType(str, Enum):
    PERSON = "person"
    ORGANIZATION = "organization"
    LOCATION = "location"
    EVENT = "event"
    CASE = "case"
    EVIDENCE = "evidence"
    VEHICLE = "vehicle"
    DIGITAL_ASSET = "digital_asset"


class SourceType(str, Enum):
    CASE_FILE = "case_file"
    PUBLIC_RECORD = "public_record"
    INTERVIEW = "interview"
    OPEN_SOURCE = "open_source"
    USER_REPORT = "user_report"
    OTHER = "other"


class VerificationStatus(str, Enum):
    UNVERIFIED = "unverified"
    CORROBORATED = "corroborated"
    DISPUTED = "disputed"


class RelationType(str, Enum):
    ASSOCIATED_WITH = "associated_with"
    MENTIONED_IN = "mentioned_in"
    MEMBER_OF = "member_of"
    EMPLOYED_BY = "employed_by"
    LOCATED_AT = "located_at"
    COMMUNICATED_WITH = "communicated_with"
    FINANCIAL_LINK = "financial_link"
    FAMILY_LINK = "family_link"
    OBSERVED_AT = "observed_at"
    PARTICIPATED_IN = "participated_in"
    OWNS = "owns"
    REPORTED_BY = "reported_by"
    CORROBORATES = "corroborates"
    CONTRADICTS = "contradicts"
    LINKED_TO = "linked_to"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def validate_attributes(value: dict[str, Any]) -> dict[str, Any]:
    if len(value) > 30:
        raise ValueError("attributes may contain at most 30 keys")
    if any(not key or len(key) > 80 for key in value):
        raise ValueError("attribute keys must contain 1 to 80 characters")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("attributes must contain valid JSON values") from exc
    if len(encoded.encode("utf-8")) > 8_192:
        raise ValueError("attributes must not exceed 8 KiB")
    return value


class SourceCreate(StrictModel):
    title: str = Field(min_length=1, max_length=160)
    source_type: SourceType
    reference_uri: AnyHttpUrl | None = None
    collected_at: datetime | None = None
    reliability: float = Field(default=0.5, ge=0, le=1)
    notes: str = Field(default="", max_length=2_000)


class NodeCreate(StrictModel):
    kind: NodeType
    label: str = Field(min_length=1, max_length=160)
    summary: str = Field(default="", max_length=2_000)
    attributes: dict[str, Any] = Field(default_factory=dict)
    source_id: UUID
    confidence: float = Field(default=0.5, ge=0, le=1)
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED

    _validate_attributes = field_validator("attributes")(validate_attributes)


class NodePatch(StrictModel):
    label: str | None = Field(default=None, min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=2_000)
    attributes: dict[str, Any] | None = None
    verification_status: VerificationStatus | None = None

    _validate_attributes = field_validator("attributes")(lambda v: validate_attributes(v) if v is not None else v)

    @model_validator(mode="after")
    def at_least_one_change(self) -> "NodePatch":
        if not self.model_fields_set or all(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("provide at least one non-null field to update")
        return self


class RelationshipCreate(StrictModel):
    source_node_id: UUID
    target_node_id: UUID
    relation_type: RelationType
    description: str = Field(default="", max_length=2_000)
    source_id: UUID
    confidence: float = Field(default=0.5, ge=0, le=1)
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED

    @model_validator(mode="after")
    def distinct_endpoints(self) -> "RelationshipCreate":
        if self.source_node_id == self.target_node_id:
            raise ValueError("a relationship must connect two different nodes")
        return self


class RelationshipPatch(StrictModel):
    description: str | None = Field(default=None, max_length=2_000)
    confidence: float | None = Field(default=None, ge=0, le=1)
    verification_status: VerificationStatus | None = None

    @model_validator(mode="after")
    def at_least_one_change(self) -> "RelationshipPatch":
        if not self.model_fields_set or all(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("provide at least one non-null field to update")
        return self


class SourceOut(BaseModel):
    id: UUID
    title: str
    source_type: SourceType
    reference_uri: str | None
    collected_at: str | None
    reliability: float
    notes: str
    created_at: str


class NodeOut(BaseModel):
    id: UUID
    kind: NodeType
    label: str
    summary: str
    attributes: dict[str, Any]
    source_id: UUID
    confidence: float
    verification_status: VerificationStatus
    created_at: str
    updated_at: str
    archived_at: str | None = None
    source_title: str | None = None


class RelationshipOut(BaseModel):
    id: UUID
    source_node_id: UUID
    target_node_id: UUID
    relation_type: RelationType
    description: str
    source_id: UUID
    confidence: float
    verification_status: VerificationStatus
    created_at: str
    archived_at: str | None = None
    source_label: str | None = None
    target_label: str | None = None
    source_title: str | None = None


class HealthOut(BaseModel):
    status: str


class PathOut(BaseModel):
    found: bool
    nodes: list[NodeOut]
    relationships: list[dict[str, Any]]
    interpretation: str


class ArchiveOut(BaseModel):
    id: UUID
    status: str
    archived_at: str
