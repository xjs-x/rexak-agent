"""SRC 成果输入；持久化仍归 Finding / Verification / Artifact。"""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_workbench.contracts.enums import FindingCategory

EvidenceRole = Literal["baseline", "mutation", "control", "proof", "supporting", "refutation"]


class EvidenceBinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_id: UUID
    role: EvidenceRole = "supporting"
    note: str = Field(default="", max_length=1000)


class FindingDraft(BaseModel):
    """省略的字段保留原值；首次登记允许只有标题及一个异常观察。"""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=512)
    category: FindingCategory | None = None
    description: str | None = Field(default=None, max_length=4000)
    asset_id: UUID | None = None
    identity_id: UUID | None = None
    affected_asset: str | None = Field(default=None, max_length=1000)
    entry: str | None = Field(default=None, max_length=1000)
    expected_behavior: str | None = Field(default=None, max_length=2000)
    observed_behavior: str | None = Field(default=None, max_length=2000)
    impact: str | None = Field(default=None, max_length=2000)
    supported_impact: str | None = Field(default=None, max_length=2000)
    potential_impact: str | None = Field(default=None, max_length=2000)
    impact_scope: Literal["proven", "partially_proven", "potential_only", "unknown"] | None = None
    preconditions: list[str] | None = Field(default=None, max_length=30)
    steps: list[str] | None = Field(default=None, max_length=40)
    evidence: list[EvidenceBinding] | None = Field(default=None, max_length=40)
    limitations: list[str] | None = Field(default=None, max_length=30)
    remediation: str | None = Field(default=None, max_length=2000)
    severity: str | None = Field(default=None, max_length=64)
    severity_basis: str | None = Field(default=None, max_length=1000)
    related_finding_ids: list[UUID] | None = Field(default=None, max_length=30)

    @field_validator("preconditions", "steps", "limitations")
    @classmethod
    def bounded_items(cls, items: list[str] | None) -> list[str] | None:
        if items is not None and any(not item.strip() or len(item) > 1000 for item in items):
            raise ValueError("条目必须是 1–1000 字的可读摘要；长正文请引用工件")
        return items


class EvidenceAssertion(BaseModel):
    """声明式原件断言，不执行模型提供的代码或正则。JSON 路径用 RFC6901 pointer。"""

    model_config = ConfigDict(extra="forbid")

    artifact_id: UUID
    role: EvidenceRole
    predicate: Literal["json_equals", "text_contains"]
    pointer: str = Field(default="", max_length=500)
    expected: str | int | float | bool | None
    rationale: str = Field(min_length=1, max_length=1000)

    @field_validator("expected")
    @classmethod
    def bounded_literal(
        cls, value: str | int | float | bool | None
    ) -> str | int | float | bool | None:
        if isinstance(value, str) and len(value) > 2000:
            raise ValueError("断言只保存短字面量，长正文请保留在原始 Artifact")
        return value


class EvidenceReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    mode: Literal["evidence_review", "independent_retest"] = "evidence_review"
    assertions: list[EvidenceAssertion] = Field(default_factory=list, max_length=30)
    interpretation: str = Field(min_length=1, max_length=2000)
    test_conditions: str = Field(min_length=1, max_length=2000)
    limitations: str = Field(min_length=1, max_length=2000)
    request_confirmation: bool = False
    recheck_operation_ids: list[UUID] = Field(default_factory=list, max_length=20)
