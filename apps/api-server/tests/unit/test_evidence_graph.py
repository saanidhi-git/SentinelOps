from causality.effects import CAN_CAUSE
from causality.signals import SignalKind
from knowledge.evidence_graph import build_graph
from signal_helpers import signal


def test_every_kind_is_covered_and_nothing_causes_itself():
    assert set(CAN_CAUSE) == set(SignalKind)

    def reach(kind, seen=()):
        assert kind not in seen, f"{kind} can cause itself"
        for effect in CAN_CAUSE[kind]:
            reach(effect, (*seen, kind))

    for kind in SignalKind:
        reach(kind)


def test_effects_are_followed_through_other_signals():
    graph = build_graph([signal("memory"), signal("out_of_memory"), signal("traffic_drop")])
    assert graph.effects["memory"] == {"out_of_memory"}
    assert graph.reachable_from("memory") == {"out_of_memory", "traffic_drop"}


def test_an_effect_cannot_come_before_its_cause():
    graph = build_graph([signal("change", before=10), signal("timeout", before=25)])
    assert graph.effects["change"] == set()
    assert graph.earlier_problems["change"] == {"timeout"}


def test_earlier_problems_count_even_when_unrelated_but_changes_do_not():
    graph = build_graph([signal("change", before=10), signal("disk_full", before=25)])
    assert graph.earlier_problems == {"change": {"disk_full"}, "disk_full": set()}

    graph = build_graph([signal("change", before=60), signal("disk_full", before=25)])
    assert graph.earlier_problems["disk_full"] == set()


def test_small_clock_differences_are_accepted():
    graph = build_graph([signal("change", before=10), signal("timeout", before=10.5)])
    assert graph.effects["change"] == {"timeout"}


def test_what_if_a_signal_had_not_happened():
    graph = build_graph([signal("change"), signal("disk_full"), signal("cpu"), signal("errors")])
    # Errors also follow from the full disk, but nothing else explains the CPU use.
    assert graph.unexplained_without("change") == {"cpu"}

    alone = build_graph([signal("change"), signal("cpu"), signal("errors")])
    assert alone.unexplained_without("change") == {"cpu", "errors"}
