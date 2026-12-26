import pytest
from core.resilience.fallback_classifier import IncidentCategory, classify_by_rules


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Errors right after the new release was deployed", IncidentCategory.DEPLOYMENT),
        ("Pod killed: OOM, memory at 99%", IncidentCategory.RESOURCE),
        ("Upstream payment provider is slow", IncidentCategory.DEPENDENCY),
        ("Feature flag misconfigured", IncidentCategory.CONFIGURATION),
        ("DNS lookups failing, host unreachable", IncidentCategory.NETWORK),
        ("Something is odd", IncidentCategory.UNKNOWN),
        ("", IncidentCategory.UNKNOWN),
    ],
)
def test_category_from_keywords(text, category):
    assert classify_by_rules(text).category is category


def test_words_inside_other_words_do_not_count():
    # "room" contains "oom", and "released" is not the keyword "release".
    assert classify_by_rules("Meeting room was released").category is IncidentCategory.UNKNOWN


def test_a_tie_is_unknown_and_confidence_is_capped():
    assert classify_by_rules("CPU high and DNS slow").category is IncidentCategory.UNKNOWN
    many = classify_by_rules("cpu memory oom throttled saturation disk full no space left")
    assert many.confidence == 0.6
