from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


ToolHandler = Callable[..., Any]


@dataclass
class ToolDefinition:
    name: str
    description: str
    handler: ToolHandler


@dataclass
class ToolInvocation:
    name: str
    description: str
    success: bool
    payload: Any


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        handler: ToolHandler,
    ) -> None:
        self._tools[name] = ToolDefinition(
            name=name,
            description=description,
            handler=handler,
        )

    def invoke(self, name: str, **kwargs: Any) -> ToolInvocation:
        if name not in self._tools:
            raise KeyError(f"Tool not registered: {name}")

        tool = self._tools[name]
        payload = tool.handler(**kwargs)
        return ToolInvocation(
            name=tool.name,
            description=tool.description,
            success=True,
            payload=payload,
        )

    def list_names(self) -> list[str]:
        return sorted(self._tools)
