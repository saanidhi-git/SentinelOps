"""Group log lines that differ only in ids, numbers or times."""

import re
from dataclasses import dataclass
from datetime import datetime

from tools.loki.client import LogLine

_VARIABLE_PARTS = [
    (re.compile(r"\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?"), "<time>"),
    (re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I), "<id>"),
    (re.compile(r"\b(?=[a-f]*\d)[0-9a-f]{12,}\b", re.I), "<id>"),
    (re.compile(r"\d+(?:\.\d+)*"), "<n>"),
]


@dataclass
class LogPattern:
    pattern: str
    example: str
    count: int
    first_seen: datetime
    last_seen: datetime


def to_pattern(text: str) -> str:
    for expression, placeholder in _VARIABLE_PARTS:
        text = expression.sub(placeholder, text)
    return text


def group_lines(lines: list[LogLine]) -> list[LogPattern]:
    """Return patterns, most frequent first."""
    groups: dict[str, LogPattern] = {}
    for line in lines:
        key = to_pattern(line.text)
        group = groups.get(key)
        if group is None:
            groups[key] = LogPattern(key, line.text, 1, line.time, line.time)
            continue
        group.count += 1
        group.first_seen = min(group.first_seen, line.time)
        group.last_seen = max(group.last_seen, line.time)
    return sorted(groups.values(), key=lambda group: group.count, reverse=True)
