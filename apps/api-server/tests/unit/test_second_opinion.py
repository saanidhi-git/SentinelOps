import json

import pytest
from agent_helpers import NO_LLM, llm_with, make_incident
from agents.rootcause_agent.second_opinion import ask_second_opinion
from causality.ranking import rank_candidates
from knowledge.evidence_graph import build_graph
from llm_helpers import FakeProvider, completion
from signal_helpers import signal

SIGNALS = [signal("memory"), signal("change", 0.2), signal("errors")]


async def ask(llm):
    candidates = rank_candidates(build_graph(SIGNALS))
    return await ask_second_opinion(llm, make_incident(), SIGNALS, candidates)


def answering(candidate_id):
    body = json.dumps({"candidate_id": candidate_id, "explanation": "Because."})
    return FakeProvider("a", completion(body))


@pytest.mark.parametrize("choice", ["memory", "change", "unclear"])
async def test_listed_choices_are_accepted(choice):
    assert (await ask(llm_with(answering(choice)))).candidate_id == choice


@pytest.mark.parametrize("choice", ["errors", "solar flare"])
async def test_other_choices_are_dropped(choice):
    assert await ask(llm_with(answering(choice))) is None


async def test_no_llm_means_no_opinion():
    assert await ask(NO_LLM) is None


async def test_our_own_ranking_is_not_revealed():
    provider = answering("memory")
    await ask(llm_with(provider))
    question = json.loads(provider.requests[0].content)["messages"][1]["content"]
    assert "Candidate ids: change, memory" in question
    assert "strength" not in question
