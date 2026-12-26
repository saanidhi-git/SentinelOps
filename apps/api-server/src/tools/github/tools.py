"""Find out what changed before an incident. A service's repository has the service's name."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from pydantic import Field, StringConstraints

from tools.github.client import GitHubClient
from tools.redact import redact
from tools.registry import ServiceName, Tool, ToolArguments

_MAX_FILES = 20
_MAX_PATCH_LENGTH = 1500


class RecentDeploymentsArguments(ToolArguments):
    service: ServiceName
    hours: int = Field(default=24, ge=1, le=168, description="How far back to look")


class CommitChangesArguments(ToolArguments):
    service: ServiceName
    sha: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{7,40}$")]


def github_tools(client: GitHubClient) -> list[Tool]:
    async def recent_deployments(args: RecentDeploymentsArguments) -> dict[str, Any]:
        since = datetime.now(UTC) - timedelta(hours=args.hours)
        deployments = await client.deployments_since(args.service, since, limit=10)
        return {
            "service": args.service,
            "hours": args.hours,
            "deployments": [
                {
                    "sha": item.sha,
                    "environment": item.environment,
                    "created_at": item.created_at.isoformat(),
                    "state": item.state,
                }
                for item in deployments
            ],
        }

    async def commit_changes(args: CommitChangesArguments) -> dict[str, Any]:
        commit = await client.commit(args.service, args.sha)
        return {
            "service": args.service,
            "sha": commit.sha,
            "message": redact(commit.message)[:1000],
            "files_changed": len(commit.files),
            "files": [
                {
                    "path": item.path,
                    "additions": item.additions,
                    "deletions": item.deletions,
                    "patch": redact(item.patch)[:_MAX_PATCH_LENGTH],
                }
                for item in commit.files[:_MAX_FILES]
            ],
        }

    return [
        Tool(
            name="get_recent_deployments",
            description="List a service's latest deployments, newest first, with their state.",
            arguments=RecentDeploymentsArguments,
            run=recent_deployments,
        ),
        Tool(
            name="get_commit_changes",
            description="Show the message and changed files of one commit of a service.",
            arguments=CommitChangesArguments,
            run=commit_changes,
        ),
    ]
