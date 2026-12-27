"""A graph with signals as nodes and "may have caused" as edges."""

from dataclasses import dataclass, field
from datetime import timedelta

from causality.effects import CAN_CAUSE
from causality.signals import Signal, SignalKind

# Clocks on different machines disagree a little.
_CLOCK_TOLERANCE = timedelta(minutes=1)


@dataclass
class EvidenceGraph:
    signals: dict[str, Signal] = field(default_factory=dict)
    effects: dict[str, set[str]] = field(default_factory=dict)
    # Problems that were already there before each signal, so it cannot have started them.
    earlier_problems: dict[str, set[str]] = field(default_factory=dict)

    def reachable_from(self, start: str) -> set[str]:
        """Everything this signal may have caused, directly or through others."""
        found: set[str] = set()
        waiting = [start]
        while waiting:
            for effect in self.effects[waiting.pop()]:
                if effect not in found:
                    found.add(effect)
                    waiting.append(effect)
        return found

    def unexplained_without(self, removed: str) -> set[str]:
        """Which signals would lose every possible explanation if this one had not happened?"""
        explained = self.reachable_from(removed)
        for signal_id in self.signals:
            # Signals that `removed` caused would be gone too, so they explain nothing.
            if signal_id != removed and signal_id not in explained:
                explained = explained - self.reachable_from(signal_id)
        return explained


def build_graph(signals: list[Signal]) -> EvidenceGraph:
    graph = EvidenceGraph(signals={signal.evidence_id: signal for signal in signals})
    for cause in signals:
        effects: set[str] = set()
        earlier: set[str] = set()
        for other in signals:
            if _clearly_before(other, cause):
                # An earlier deployment is not a problem in itself.
                if other.kind is not SignalKind.CHANGE:
                    earlier.add(other.evidence_id)
            elif other.kind in CAN_CAUSE[cause.kind]:
                effects.add(other.evidence_id)
        graph.effects[cause.evidence_id] = effects
        graph.earlier_problems[cause.evidence_id] = earlier
    return graph


def _clearly_before(first: Signal, second: Signal) -> bool:
    if first.first_seen is None or second.first_seen is None:
        return False
    return first.first_seen + _CLOCK_TOLERANCE < second.first_seen
