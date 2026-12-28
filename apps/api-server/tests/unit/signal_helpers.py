"""Short ways to write signals and evidence in tests."""

from datetime import datetime, timedelta

from agent_helpers import NOON
from agents._base.report import Evidence
from causality.signals import Signal, SignalKind


def minutes_before(minutes: float) -> datetime:
    return NOON - timedelta(minutes=minutes)


def signal(kind: str, strength: float = 0.7, before: float | None = None) -> Signal:
    """The evidence id is the kind. `before` is minutes before noon."""
    return Signal(
        kind=SignalKind(kind),
        evidence_id=kind,
        summary=f"{kind} seen.",
        strength=strength,
        first_seen=None if before is None else minutes_before(before),
    )


def metric(name: str, strength: float = 0.7, ratio: float = 3) -> Evidence:
    return Evidence(
        id=f"metrics:{name}",
        summary=f"{name} is unusual.",
        strength=strength,
        data={"change_ratio": ratio},
    )


def log(number: int, text: str, strength: float = 0.7, before: float = 5) -> Evidence:
    data = {"example": text, "first_seen": minutes_before(before).isoformat()}
    return Evidence(id=f"logs:{number}", summary=text, strength=strength, data=data)


def deployment(before: float, strength: float = 0.75, number: int = 1) -> Evidence:
    return Evidence(
        id=f"deployment:{number}",
        summary=f"Deployed {before:g} minutes before.",
        strength=strength,
        data={
            "created_at": minutes_before(before).isoformat(),
            "sha": "ab12cd3" + "0" * 33,
            "environment": "production",
            "risky": [],
        },
    )
