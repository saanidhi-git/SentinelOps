import json

from agent_helpers import llm_with, make_incident
from agents.router_agent.agent import RouterAgent
from llm_helpers import FakeProvider, completion
from workflow_helpers import fake_agents, workflow_of


async def run(workflow, finished=None):
    saved = []

    async def save(name, output):
        json.dumps(output)  # must be storable
        saved.append(name)

    return await workflow.run(make_incident(), finished or {}, save), saved


async def test_all_steps_run_once_in_order():
    agents = fake_agents()
    outputs, saved = await run(workflow_of(agents))
    assert saved[0] == "router" and saved[4] == "synthesis"
    assert set(saved[1:4]) == {"metrics", "logs", "deployment"}
    # Memory runs next to the other two, so its exact place is open.
    assert [name for name in saved[5:] if name != "memory"] == ["root_cause", "remediation"]
    assert [agent.runs for agent in agents] == [1, 1, 1]
    assert len(outputs["synthesis"]["evidence"]) == 3
    assert outputs["root_cause"]["title"] == "A recent deployment"
    assert outputs["remediation"]["options"][0]["action"]["kind"] == "rollback_deployment"


async def test_specialists_the_router_skips_do_not_run():
    body = json.dumps({"category": "network", "confidence": 0.9, "reason": "DNS"})
    router = RouterAgent(llm_with(FakeProvider("a", completion(body))))
    outputs, _ = await run(workflow_of(fake_agents(), router))
    assert "deployment" not in outputs
    assert {"metrics", "logs", "remediation"} <= set(outputs)


async def test_one_crashing_agent_does_not_stop_the_others():
    outputs, _ = await run(workflow_of(fake_agents(logs=RuntimeError("bug"))))
    assert outputs["logs"]["quality"] == "missing"
    assert outputs["synthesis"]["quality"] == "partial"
    assert len(outputs["synthesis"]["evidence"]) == 2


async def test_finished_steps_are_not_repeated():
    first, _ = await run(workflow_of(fake_agents()))
    finished = {name: first[name] for name in ("router", "metrics")}
    agents = fake_agents()
    outputs, saved = await run(workflow_of(agents), finished)
    assert [agent.runs for agent in agents] == [0, 1, 1]
    assert set(saved) == {"logs", "deployment", "synthesis", "memory", "root_cause", "remediation"}
    assert outputs == first
