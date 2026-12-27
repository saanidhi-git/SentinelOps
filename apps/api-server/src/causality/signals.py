"""Turn evidence into signals: what kind of thing happened, and when it was first seen."""

import re
from datetime import datetime
from enum import StrEnum

from agents._base.report import Evidence
from pydantic import BaseModel
from tools.prometheus.tools import Metric


class SignalKind(StrEnum):
    CHANGE = "change"
    TRAFFIC_RISE = "traffic_rise"
    TRAFFIC_DROP = "traffic_drop"
    CPU = "cpu"
    MEMORY = "memory"
    LATENCY = "latency"
    ERRORS = "errors"
    OUT_OF_MEMORY = "out_of_memory"
    DISK_FULL = "disk_full"
    NETWORK = "network"
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    ACCESS_DENIED = "access_denied"
    OTHER_ERROR = "other_error"


class Signal(BaseModel):
    kind: SignalKind
    evidence_id: str
    summary: str
    strength: float
    # Unknown for metrics, which are averages over a period.
    first_seen: datetime | None = None


_METRICS = {
    Metric.ERROR_RATE: SignalKind.ERRORS,
    Metric.LATENCY_P95: SignalKind.LATENCY,
    Metric.CPU: SignalKind.CPU,
    Metric.MEMORY: SignalKind.MEMORY,
}
# The first match wins, so specific problems come before general ones.
_LOG_TEXTS = [
    (SignalKind.OUT_OF_MEMORY, r"out ?of ?memory|\boom\b|oomkilled|heap space"),
    (SignalKind.DISK_FULL, r"no space left|disk (is )?full|disk quota"),
    (
        SignalKind.NETWORK,
        r"\bdns\b|name resolution|no such host|unreachable|certificate|\btls\b|\bssl\b",
    ),
    (
        SignalKind.CONNECTION,
        r"connection (was )?(refused|reset|closed)|too many connections|connection pool"
        r"|could not connect|\beconn(refused|reset)\b",
    ),
    (SignalKind.TIMEOUT, r"time[d]?[ -]?out|deadline exceeded"),
    (
        SignalKind.ACCESS_DENIED,
        r"permission denied|access denied|unauthorized|forbidden|authentication failed",
    ),
]
_LOG_PATTERNS = [(kind, re.compile(text, re.IGNORECASE)) for kind, text in _LOG_TEXTS]


def to_signal(evidence: Evidence) -> Signal:
    source, _, name = evidence.id.partition(":")
    data = evidence.data
    first_seen = None
    if source == "deployment":
        kind, first_seen = SignalKind.CHANGE, data["created_at"]
    elif source == "metrics" and name == Metric.REQUEST_RATE:
        kind = SignalKind.TRAFFIC_RISE if data["change_ratio"] > 1 else SignalKind.TRAFFIC_DROP
    elif source == "metrics":
        kind = _METRICS[Metric(name)]
    elif source == "logs":
        kind, first_seen = _log_kind(data["example"]), data["first_seen"]
    else:
        raise ValueError(f"Unknown evidence source: {source}")
    return Signal(
        kind=kind,
        evidence_id=evidence.id,
        summary=evidence.summary,
        strength=evidence.strength,
        first_seen=first_seen,
    )


def _log_kind(text: str) -> SignalKind:
    for kind, pattern in _LOG_PATTERNS:
        if pattern.search(text):
            return kind
    return SignalKind.OTHER_ERROR
