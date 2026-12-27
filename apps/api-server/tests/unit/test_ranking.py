import pytest
from causality.ranking import rank_candidates
from knowledge.evidence_graph import build_graph
from signal_helpers import signal


def rank(*signals):
    return rank_candidates(build_graph(list(signals)))


def test_the_start_of_the_chain_beats_its_middle():
    ranked = rank(signal("memory"), signal("out_of_memory"), signal("errors"))
    assert [c.kind for c in ranked] == ["memory", "out_of_memory"]
    assert ranked[0].explains == ["errors", "out_of_memory"]


def test_symptoms_are_never_root_causes():
    assert rank(signal("errors"), signal("latency"), signal("traffic_drop")) == []


def test_change_after_the_first_error_is_less_suspicious():
    good, bad = [
        rank(signal("change", before=before), signal("timeout", before=20), signal("errors"))
        for before in (30, 5)
    ]
    assert good[0].kind == "change"
    late = next(c for c in bad if c.kind == "change")
    assert late.contradicted_by == ["timeout"]
    assert bad[0].kind == "timeout"


def test_weak_old_noise_does_not_clear_a_strong_suspect():
    ranked = rank(
        signal("change", 0.8, before=10),
        signal("access_denied", 0.2, before=30),
        signal("timeout", 0.8, before=9),
        signal("errors", 0.9),
    )
    assert ranked[0].kind == "change"
    assert ranked[0].contradicted_by == ["access_denied"]


def test_shared_explanations_count_less():
    alone = rank(signal("change"), signal("errors"))[0]
    shared = next(
        c
        for c in rank(signal("change"), signal("disk_full", 0.1), signal("errors"))
        if c.kind == "change"
    )
    assert alone.only_explanation_for == ["errors"]
    assert shared.only_explanation_for == []
    assert shared.score < alone.score


@pytest.mark.parametrize("strength", [0.0, 1.0])
def test_scores_stay_between_zero_and_one(strength):
    kinds = ["change", "traffic_rise", "cpu", "memory", "timeout", "errors", "latency"]
    for candidate in rank(*(signal(kind, strength) for kind in kinds)):
        assert 0 <= candidate.score <= 1


def test_nothing_to_explain():
    assert rank() == []
    [only] = rank(signal("change"))
    assert only.score == pytest.approx(0.28)
