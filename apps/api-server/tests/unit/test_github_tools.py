import pytest
from tool_helpers import json_client
from tools.github.client import GitHubClient
from tools.github.tools import github_tools
from tools.registry import ToolRegistry

COMMIT = {
    "sha": "abc1234",
    "commit": {"message": "Rotate key"},
    "files": [
        {"filename": f"{n}.env", "additions": 1, "deletions": 0, "patch": "+API_KEY=s3cret\n" * 500}
        for n in range(30)
    ],
}


@pytest.fixture
def registry():
    registry = ToolRegistry()
    registry.add(*github_tools(GitHubClient(json_client(COMMIT), "acme")))
    return registry


async def test_large_commit_is_shortened_and_redacted(registry):
    arguments = {"service": "payment-api", "sha": "abc1234"}
    result = await registry.execute("get_commit_changes", arguments)
    assert (result.data["files_changed"], len(result.data["files"])) == (30, 20)
    assert len(result.data["files"][0]["patch"]) <= 1500
    assert "s3cret" not in str(result.data)


@pytest.mark.parametrize("bad", [{"sha": "../../user"}, {"service": "../other"}])
async def test_path_tricks_are_refused(registry, bad):
    arguments = {"service": "payment-api", "sha": "abc1234"} | bad
    result = await registry.execute("get_commit_changes", arguments)
    assert "Invalid arguments" in result.error
