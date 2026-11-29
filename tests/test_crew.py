import pytest

from kyc_aml.agents.crew import heuristic_verdict


def test_heuristic_escalates_on_sanctions_hit():
    v = heuristic_verdict({"findings": {"summary": "- Counterparty X: 1 potential sanctions match(es)"},
                           "triage": {"risk_level": "medium", "red_flags": []}})
    assert v.escalate is True


def test_heuristic_does_not_escalate_low_without_hits():
    v = heuristic_verdict({"findings": {"summary": "- nothing"},
                           "triage": {"risk_level": "low", "red_flags": []}})
    assert v.escalate is False


def test_crew_is_configured(monkeypatch, policy_store):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    pytest.importorskip("crewai")
    from kyc_aml.agents.crew import build_crew
    from kyc_aml.tools.kyc_tools import KycTools

    crew = build_crew(KycTools(lambda: None, policy_store))
    assert [a.role for a in crew.agents] == [
        "Transaction Analyst", "Customer Risk Assessor", "Senior AML Reviewer"]
    assert crew.tasks[-1].output_pydantic.__name__ == "CrewVerdict"
