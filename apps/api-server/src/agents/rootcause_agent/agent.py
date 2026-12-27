"""Decide on a root cause from ranked evidence, and be open about doubt."""

from enum import StrEnum

from causality.ranking import Candidate, rank_candidates
from causality.signals import SignalKind, to_signal
from core.resilience.resilient_llm_client import ResilientLLMClient
from knowledge.evidence_graph import build_graph
from pydantic import BaseModel, Field

from agents._base.report import IncidentContext, Quality
from agents.rootcause_agent.second_opinion import UNCLEAR, ask_second_opinion
from agents.synthesis_agent import Synthesis


class Verdict(StrEnum):
    LIKELY = "likely"
    POSSIBLE = "possible"
    UNKNOWN = "unknown"


class RootCause(BaseModel):
    verdict: Verdict
    title: str
    explanation: str
    confidence: float = Field(ge=0, le=1, description="A score, not a measured probability")
    cause: Candidate | None = None
    alternatives: list[Candidate] = Field(default_factory=list)
    doubts: list[str] = Field(default_factory=list)
    llm_explanation: str | None = None


_TITLES = {
    SignalKind.CHANGE: "A recent deployment",
    SignalKind.TRAFFIC_RISE: "A sudden rise in traffic",
    SignalKind.CPU: "CPU saturation",
    SignalKind.MEMORY: "Rising memory use",
    SignalKind.OUT_OF_MEMORY: "The service ran out of memory",
    SignalKind.DISK_FULL: "A full disk",
    SignalKind.NETWORK: "A network, DNS or certificate problem",
    SignalKind.CONNECTION: "Failing connections to a dependency",
    SignalKind.TIMEOUT: "A slow or unresponsive dependency",
    SignalKind.ACCESS_DENIED: "Missing permissions or invalid credentials",
    SignalKind.OTHER_ERROR: "An error inside the application",
}
_LIKELY, _POSSIBLE = 0.6, 0.35
_CLEAR_LEAD = 0.1
_MAX_CONFIDENCE = 0.9
_QUALITY_FACTOR = {Quality.GOOD: 1.0, Quality.PARTIAL: 0.85, Quality.MISSING: 0.4}
_DISAGREEMENT_FACTOR = 0.8


class RootCauseAgent:
    def __init__(self, llm: ResilientLLMClient) -> None:
        self._llm = llm

    async def analyze(self, incident: IncidentContext, synthesis: Synthesis) -> RootCause:
        signals = [to_signal(item) for item in synthesis.evidence]
        candidates = rank_candidates(build_graph(signals))
        if not candidates:
            return RootCause(
                verdict=Verdict.UNKNOWN,
                title="Unknown",
                explanation="Nothing was found that could have started this incident.",
                confidence=0,
                doubts=list(synthesis.problems),
            )

        best, others = candidates[0], candidates[1:]
        summaries = {signal.evidence_id: signal.summary for signal in signals}
        confidence = best.score * _QUALITY_FACTOR[synthesis.quality]
        doubts = [f"Not checked: {problem}" for problem in synthesis.problems]
        if best.contradicted_by:
            doubts.append("Some problems were already seen before this happened.")

        # A later link of the same chain is not a competing explanation.
        rivals = [other for other in others if other.evidence_id not in best.explains]
        close = bool(rivals) and best.score - rivals[0].score < _CLEAR_LEAD
        if close:
            doubts.append(f"Almost as likely: {_TITLES[rivals[0].kind].lower()}.")

        opinion = await ask_second_opinion(self._llm, incident, signals, candidates)
        agrees = opinion is not None and opinion.candidate_id == best.evidence_id
        if opinion is not None and not agrees:
            confidence *= _DISAGREEMENT_FACTOR
            chosen = next((c for c in others if c.evidence_id == opinion.candidate_id), None)
            doubts.append(
                "The LLM found the evidence unclear."
                if opinion.candidate_id == UNCLEAR or chosen is None
                else f"The LLM suspects something else: {_TITLES[chosen.kind].lower()}."
            )

        confidence = round(min(confidence, _MAX_CONFIDENCE), 2)
        return RootCause(
            verdict=_verdict(confidence, close=close),
            title=_TITLES[best.kind],
            explanation=_explain(best, summaries),
            confidence=confidence,
            cause=best,
            alternatives=others[:3],
            doubts=doubts,
            llm_explanation=opinion.explanation if agrees else None,
        )


def _verdict(confidence: float, *, close: bool) -> Verdict:
    if confidence >= _LIKELY and not close:
        return Verdict.LIKELY
    return Verdict.POSSIBLE if confidence >= _POSSIBLE else Verdict.UNKNOWN


def _explain(best: Candidate, summaries: dict[str, str]) -> str:
    text = summaries[best.evidence_id]
    if best.explains:
        text += " This could have led to: " + " ".join(summaries[i] for i in best.explains)
    return text
