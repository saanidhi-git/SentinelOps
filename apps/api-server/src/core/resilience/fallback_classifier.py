"""Sort incidents by keywords when no LLM is available."""

import re
from enum import StrEnum

from pydantic import BaseModel, Field


class IncidentCategory(StrEnum):
    DEPLOYMENT = "deployment"
    RESOURCE = "resource"
    DEPENDENCY = "dependency"
    CONFIGURATION = "configuration"
    NETWORK = "network"
    UNKNOWN = "unknown"


class Classification(BaseModel):
    category: IncidentCategory
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(max_length=500)


_KEYWORDS: dict[IncidentCategory, tuple[str, ...]] = {
    IncidentCategory.DEPLOYMENT: (
        "deploy", "deployed", "deployment", "release", "rollout", "new version", "canary",
    ),
    IncidentCategory.RESOURCE: (
        "cpu", "memory", "oom", "out of memory", "disk full", "no space left", "throttled",
        "saturation",
    ),
    IncidentCategory.DEPENDENCY: (
        "upstream", "downstream", "dependency", "third-party", "connection pool", "database down",
        "redis", "postgres",
    ),
    IncidentCategory.CONFIGURATION: (
        "config", "configuration", "misconfigured", "environment variable", "feature flag",
        "invalid setting",
    ),
    IncidentCategory.NETWORK: (
        "dns", "network", "packet loss", "connection refused", "connection reset", "tls",
        "certificate", "unreachable",
    ),
}
# Rules only see words, so they never claim to be as sure as a good model could be.
_MAX_CONFIDENCE = 0.6


def _mentions(text: str, keyword: str) -> bool:
    return re.search(rf"\b{re.escape(keyword)}\b", text) is not None


def classify_by_rules(text: str) -> Classification:
    lowered = text.lower()
    matches = {
        category: [word for word in keywords if _mentions(lowered, word)]
        for category, keywords in _KEYWORDS.items()
    }
    ranked = sorted(matches.items(), key=lambda item: len(item[1]), reverse=True)
    (best, words), (_, runner_up) = ranked[0], ranked[1]
    if not words:
        return Classification(
            category=IncidentCategory.UNKNOWN, confidence=0, reason="No known keywords found"
        )
    if len(words) == len(runner_up):
        return Classification(
            category=IncidentCategory.UNKNOWN,
            confidence=0.1,
            reason="Keywords point to more than one category",
        )
    confidence = min(_MAX_CONFIDENCE, 0.3 + 0.1 * (len(words) - len(runner_up)))
    return Classification(
        category=best, confidence=confidence, reason="Matched keywords: " + ", ".join(words)
    )
