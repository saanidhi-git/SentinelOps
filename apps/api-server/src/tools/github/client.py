"""Deployments and commits from the GitHub REST API."""

from dataclasses import dataclass
from datetime import datetime

import httpx

from tools.http import JsonReader
from tools.registry import ToolError


@dataclass(frozen=True)
class Deployment:
    id: int
    sha: str
    environment: str
    created_at: datetime
    state: str


@dataclass(frozen=True)
class ChangedFile:
    path: str
    additions: int
    deletions: int
    patch: str


@dataclass(frozen=True)
class Commit:
    sha: str
    message: str
    files: list[ChangedFile]


class GitHubClient:
    def __init__(self, client: httpx.AsyncClient, owner: str) -> None:
        self._reader = JsonReader(client, "GitHub")
        self._owner = owner

    async def deployments_since(self, repo: str, since: datetime, limit: int) -> list[Deployment]:
        """Return deployments newest first, each with its latest state."""
        path = f"/repos/{self._owner}/{repo}/deployments"
        found = []
        try:
            for item in await self._reader.get(path, {"per_page": limit}):
                created_at = datetime.fromisoformat(item["created_at"])
                if created_at < since:
                    continue
                statuses = await self._reader.get(f"{path}/{item['id']}/statuses", {"per_page": 1})
                found.append(
                    Deployment(
                        id=item["id"],
                        sha=item["sha"],
                        environment=item["environment"],
                        created_at=created_at,
                        state=statuses[0]["state"] if statuses else "unknown",
                    )
                )
        except (KeyError, TypeError, ValueError) as exc:
            raise ToolError("GitHub returned an unexpected answer") from exc
        return found

    async def commit(self, repo: str, sha: str) -> Commit:
        body = await self._reader.get(f"/repos/{self._owner}/{repo}/commits/{sha}")
        try:
            return Commit(
                sha=body["sha"],
                message=body["commit"]["message"],
                files=[
                    ChangedFile(
                        path=item["filename"],
                        additions=item["additions"],
                        deletions=item["deletions"],
                        # Missing for binary and very large files.
                        patch=item.get("patch", ""),
                    )
                    for item in body.get("files", [])
                ],
            )
        except (KeyError, TypeError) as exc:
            raise ToolError("GitHub returned an unexpected answer") from exc
