"""原始证据声明边界和报告中的不可信 Markdown。"""

import pytest
from pydantic import ValidationError

from agent_workbench.contracts.finding_pipeline import EvidenceAssertion, EvidenceReview
from agent_workbench.domain.reports import _safe_markdown


def test_result_protocol_cannot_invent_verifier_or_store_long_body():
    with pytest.raises(ValidationError):
        EvidenceReview.model_validate(
            {
                "expected_revision": 1,
                "interpretation": "自述成功",
                "test_conditions": "未知",
                "limitations": "未知",
                "verified": True,
                "performed_by": "code",
            }
        )
    with pytest.raises(ValidationError, match="长正文"):
        EvidenceAssertion.model_validate(
            {
                "artifact_id": "00000000-0000-0000-0000-000000000001",
                "role": "proof",
                "predicate": "text_contains",
                "expected": "x" * 2001,
                "rationale": "不能塞入原文",
            }
        )


def test_report_keeps_urls_and_prevents_target_injected_sections():
    url = "https://app.example.test/orders/a_b-c?view=detail#item"
    assert _safe_markdown(url) == url
    assert _safe_markdown("## 伪造确认区").startswith("\\#")
    assert "<script>" not in _safe_markdown("<script>alert(1)</script>")
