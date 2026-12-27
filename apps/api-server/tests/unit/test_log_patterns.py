from datetime import UTC, datetime, timedelta

import pytest
from tools.loki.client import LogLine
from tools.loki.patterns import group_lines, to_pattern

NOON = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        ("timeout after 3.5s to 10.0.0.7:5432", "timeout after <n>s to <n>:<n>"),
        ("2026-01-01T10:00:00.123Z failed", "<time> failed"),
        ("order 6f1c2a3b-0000-4000-8000-1234567890ab lost", "order <id> lost"),
        ("trace 4bf92f3577b34da6a3ce929d0e0e4736", "trace <id>"),
        ("connection refused", "connection refused"),
    ],
)
def test_variable_parts_are_replaced(text, pattern):
    assert to_pattern(text) == pattern


def test_similar_lines_are_counted_together():
    lines = [
        LogLine(NOON, "disk full"),
        LogLine(NOON + timedelta(minutes=2), "timeout on order 7"),
        LogLine(NOON + timedelta(minutes=1), "timeout on order 12"),
    ]
    first, second = group_lines(lines)
    assert (first.pattern, first.count, second.count) == ("timeout on order <n>", 2, 1)
    assert first.last_seen - first.first_seen == timedelta(minutes=1)
    assert first.example == "timeout on order 7"
