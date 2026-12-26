"""A named set of tools with checked arguments, time limits and uniform results."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any

import structlog
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

logger = structlog.get_logger(__name__)

# Also safe to place inside a query or URL path.
ServiceName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")]


class ToolError(Exception):
    """A tool failed in an expected way. The message is safe to show to an agent."""


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolResult(BaseModel):
    tool: str
    ok: bool
    data: Any = None
    error: str | None = None
    duration_ms: int = 0


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    arguments: type[ToolArguments]
    run: Callable[[Any], Awaitable[Any]]
    read_only: bool = True


class ToolRegistry:
    def __init__(self, timeout_seconds: float = 15) -> None:
        self._timeout = timeout_seconds
        self._tools: dict[str, Tool] = {}

    def add(self, *tools: Tool) -> None:
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"Tool {tool.name} is already registered")
            self._tools[tool.name] = tool

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self) -> list[dict[str, Any]]:
        """Describe the read-only tools in the function-calling format LLM APIs expect."""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.arguments.model_json_schema(),
                },
            }
            for tool in self._tools.values()
            if tool.read_only
        ]

    async def execute(
        self, name: str, arguments: dict[str, Any], *, allow_writes: bool = False
    ) -> ToolResult:
        """Run a tool. Failures come back as a result, so one bad tool cannot stop an agent."""
        started = time.perf_counter()
        data, error = None, None
        try:
            data = await self._run(name, arguments, allow_writes)
        except ToolError as exc:
            error = str(exc)
        except TimeoutError:
            error = f"No answer within {self._timeout:g} seconds"
        except Exception:
            logger.exception("tool_crashed", tool=name)
            error = "Unexpected tool failure"
        duration_ms = round((time.perf_counter() - started) * 1000)
        logger.info("tool_finished", tool=name, ok=error is None, duration_ms=duration_ms)
        return ToolResult(
            tool=name, ok=error is None, data=data, error=error, duration_ms=duration_ms
        )

    async def _run(self, name: str, arguments: dict[str, Any], allow_writes: bool) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise ToolError("Unknown tool")
        if not tool.read_only and not allow_writes:
            raise ToolError("This tool changes something and was not approved")
        try:
            parsed = tool.arguments.model_validate(arguments)
        except ValidationError as exc:
            problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
            raise ToolError("Invalid arguments: " + "; ".join(problems)) from exc
        async with asyncio.timeout(self._timeout):
            return await tool.run(parsed)
