"""Root causes for remediation tests."""

from agents._base.report import Evidence
from agents.rootcause_agent.agent import RootCause, Verdict
from causality.ranking import Candidate
from causality.signals import SignalKind
from signal_helpers import deployment


def root_cause(kind: str, *, verdict: str = "likely", confidence: float = 0.8) -> RootCause:
    cause = Candidate(
        kind=SignalKind(kind),
        evidence_id="deployment:1" if kind == "change" else "logs:1",
        score=confidence,
        explains=[],
        only_explanation_for=[],
        contradicted_by=[],
    )
    return RootCause(
        verdict=Verdict(verdict), title=kind, explanation="", confidence=confidence, cause=cause
    )


def change_evidence(*risky: str) -> list[Evidence]:
    evidence = deployment(before=12)
    evidence.data["risky"] = list(risky)
    return [evidence]
