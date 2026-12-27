import asyncio

import pytest
from tools.registry import ServiceName, Tool, ToolArguments, ToolError, ToolRegistry


class Args(ToolArguments):
    service: ServiceName


async def echo(args):
    return args.service


async def fail(args):
    raise ToolError("Prometheus is down")


async def crash(args):
    raise RuntimeError("password=hunter2")


async def hang(args):
    await asyncio.sleep(60)


@pytest.fixture
def registry():
    registry = ToolRegistry(timeout_seconds=0.05)
    for run in (echo, fail, crash, hang):
        registry.add(Tool(run.__name__, "test", Args, run))
    registry.add(Tool("restart", "test", Args, echo, read_only=False))
    return registry


async def test_successful_call(registry):
    result = await registry.execute("echo", {"service": "payment-api"})
    assert (result.ok, result.data, result.error) == (True, "payment-api", None)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("fail", "Prometheus is down"),
        ("crash", "Unexpected tool failure"),
        ("hang", "No answer within 0.05 seconds"),
        ("missing", "Unknown tool"),
    ],
)
async def test_failures_become_results(registry, name, expected):
    result = await registry.execute(name, {"service": "payment-api"})
    assert (result.ok, result.error) == (False, expected)


@pytest.mark.parametrize("arguments", [{}, {"service": 'x"} or up'}, {"service": "a", "b": 1}])
async def test_bad_arguments_are_refused(registry, arguments):
    assert "Invalid arguments" in (await registry.execute("echo", arguments)).error


async def test_changing_tool_needs_approval_and_is_hidden_from_agents(registry):
    arguments = {"service": "payment-api"}
    assert "not approved" in (await registry.execute("restart", arguments)).error
    assert (await registry.execute("restart", arguments, allow_writes=True)).ok
    assert "restart" not in [s["function"]["name"] for s in registry.schemas()]


def test_duplicate_names_are_refused(registry):
    with pytest.raises(ValueError):
        registry.add(Tool("echo", "again", Args, echo))
