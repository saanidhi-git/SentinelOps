import json

import pytest
from agent_helpers import NO_LLM, llm_with, make_incident
from agents._base.report import Evidence
from agents._base.summarizer import Summarizer
from llm_helpers import FakeProvider, completion

EVIDENCE = [
    Evidence(id="metrics:cpu", summary="CPU rose.", strength=0.2),
    Evidence(id="metrics:error_rate", summary="Errors rose.", strength=0.9),
]


def answering(summary, ids):
    return FakeProvider("a", completion(json.dumps({"summary": summary, "evidence_ids": ids})))


async def test_llm_summary_is_used_when_it_cites_real_evidence():
    provider = answering("Errors and CPU rose together.", ["metrics:cpu", "metrics:error_rate"])
    result = await Summarizer(llm_with(provider)).summarize(make_incident(), EVIDENCE)
    assert result == ("Errors and CPU rose together.", "llm")


@pytest.mark.parametrize("ids", [["metrics:invented"], ["metrics:cpu", "logs:1"], []])
async def test_summary_with_invented_or_no_evidence_is_dropped(ids):
    provider = answering("The database exploded.", ids)
    result = await Summarizer(llm_with(provider)).summarize(make_incident(), EVIDENCE)
    assert result == ("Errors rose. CPU rose.", "rules")


async def test_without_llm_the_strongest_evidence_comes_first():
    result = await Summarizer(NO_LLM).summarize(make_incident(), EVIDENCE)
    assert result == ("Errors rose. CPU rose.", "rules")
