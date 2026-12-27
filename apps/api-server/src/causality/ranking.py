"""Score each possible root cause by how well it explains everything else that was seen."""

from knowledge.evidence_graph import EvidenceGraph
from pydantic import BaseModel

from causality.effects import SYMPTOMS
from causality.signals import Signal, SignalKind

# Chosen by judgment, not learned from past incidents.
_OWN_STRENGTH, _COVERAGE, _NECESSITY = 0.4, 0.4, 0.2
_MAX_ORDER_PENALTY = 0.5


class Candidate(BaseModel):
    kind: SignalKind
    evidence_id: str
    score: float
    explains: list[str]
    # What nothing else would explain if this had not happened.
    only_explanation_for: list[str]
    # Problems that had already started before this.
    contradicted_by: list[str]


def rank_candidates(graph: EvidenceGraph) -> list[Candidate]:
    """Best first. Pure symptoms, such as a high error rate, are never candidates."""
    candidates = [
        _score(graph, signal) for signal in graph.signals.values() if signal.kind not in SYMPTOMS
    ]
    return sorted(candidates, key=lambda candidate: candidate.score, reverse=True)


def _score(graph: EvidenceGraph, signal: Signal) -> Candidate:
    own_id = signal.evidence_id
    explains = graph.reachable_from(own_id)
    needed = graph.unexplained_without(own_id)
    contradicted = graph.earlier_problems[own_id]

    total = sum(s.strength for s in graph.signals.values()) - signal.strength
    explained = sum(graph.signals[other].strength for other in explains)
    coverage = explained / total if total > 0 else 0
    necessity = len(needed) / len(explains) if explains else 0

    score = _OWN_STRENGTH * signal.strength + _COVERAGE * coverage + _NECESSITY * necessity
    if contradicted:
        # In proportion, so that weak old log noise cannot clear a strong suspect.
        against = sum(graph.signals[other].strength for other in contradicted)
        score *= 1 - _MAX_ORDER_PENALTY * against / (against + explained)
    return Candidate(
        kind=signal.kind,
        evidence_id=own_id,
        score=round(score, 3),
        explains=sorted(explains),
        only_explanation_for=sorted(needed),
        contradicted_by=sorted(contradicted),
    )
