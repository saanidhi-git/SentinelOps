from datetime import UTC, datetime

import httpx
import pytest
from tool_helpers import fake_client, json_client
from tools.github.client import ChangedFile, GitHubClient
from tools.registry import ToolError


async def test_only_recent_deployments_are_returned_with_their_state():
    def handler(request):
        if request.url.path.endswith("/statuses"):
            return httpx.Response(200, json=[{"state": "failure"}])
        assert request.url.path == "/repos/acme/payment-api/deployments"
        item = {"sha": "abc1234", "environment": "production"}
        return httpx.Response(
            200,
            json=[
                item | {"id": 2, "created_at": "2026-01-02T00:00:00Z"},
                item | {"id": 1, "created_at": "2025-12-01T00:00:00Z"},
            ],
        )

    client = GitHubClient(fake_client(handler), "acme")
    since = datetime(2026, 1, 1, tzinfo=UTC)
    [deployment] = await client.deployments_since("payment-api", since, 10)
    assert (deployment.id, deployment.state) == (2, "failure")


async def test_commit_files_without_a_patch_are_kept():
    body = {
        "sha": "abc1234",
        "commit": {"message": "Raise pool size"},
        "files": [{"filename": "logo.png", "additions": 0, "deletions": 0}],
    }
    commit = await GitHubClient(json_client(body), "acme").commit("payment-api", "abc1234")
    assert commit.files == [ChangedFile("logo.png", 0, 0, "")]


async def test_unexpected_answer_is_an_error():
    client = GitHubClient(json_client({"message": "?"}), "acme")
    with pytest.raises(ToolError, match="unexpected answer"):
        await client.commit("payment-api", "abc1234")
