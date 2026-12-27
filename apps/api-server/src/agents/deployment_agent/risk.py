"""Estimate how suspicious a deployment is from its timing, result and changed files."""

import re
from datetime import timedelta

_RISKY_FILES = {
    "database migration": re.compile(r"(^|/)(migrations?|alembic)/|\.sql$", re.I),
    "configuration": re.compile(
        r"(^|/)(configs?|helm|k8s|kubernetes|terraform)/|(^|/)\.env|\.(tf|toml|ini)$", re.I
    ),
    "dependencies": re.compile(
        r"(^|/)(requirements[^/]*\.txt|package(-lock)?\.json|uv\.lock|go\.(mod|sum)|Dockerfile)$",
        re.I,
    ),
}
_FAILED_STATES = {"failure", "error"}


def risky_changes(paths: list[str]) -> list[str]:
    """Name the kinds of risky files among these paths."""
    return [
        kind
        for kind, pattern in _RISKY_FILES.items()
        if any(pattern.search(path) for path in paths)
    ]


def deployment_strength(age: timedelta, state: str, risky_kinds: int) -> float:
    """`age` is the time from the deployment to the incident."""
    if age <= timedelta(hours=1):
        strength = 0.7
    elif age <= timedelta(hours=6):
        strength = 0.45
    else:
        strength = 0.2
    if state in _FAILED_STATES:
        strength += 0.15
    return round(min(strength + 0.05 * risky_kinds, 0.95), 2)
