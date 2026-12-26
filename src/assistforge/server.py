"""The tools and skills of a product as an MCP server on this computer.

A model inside the product and an assistant from outside get the same list, so no limit
depends on which one asks.
"""

from collections.abc import Iterable
from typing import Final

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.prompts import Prompt
from mcp_types import ToolAnnotations

from assistforge.packs import Effect, Skill, Tool
from assistforge.scope import Scope
from assistforge.text import visible

_HINTS: Final = {
    Effect.READS: ToolAnnotations(read_only_hint=True, open_world_hint=False),
    Effect.PROPOSES: ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    ),
}


def build_server(
    name: str,
    *,
    title: str = "",
    version: str = "0",
    instructions: str = "",
    scope: Scope | None = None,
    tools: Iterable[Tool] = (),
    skills: Iterable[Skill] = (),
) -> MCPServer:
    """Return the server with these tools and no other, and no transport.

    ``scope`` is told to the assistant from outside, but its answers do not come through here:
    what keeps it to the subject is that no tool is about anything else.

    ``run("stdio")`` on it answers the program that started it, and opens no port.

    Raises:
        ValueError: If two tools have the same name.
    """
    offered = tuple(tools)
    if len({tool.name for tool in offered}) != len(offered):
        msg = "two tools have the same name"
        raise ValueError(msg)
    server = MCPServer(
        name,
        title=title or name,
        instructions=f"{instructions}\n\n{scope.rule}".strip() if scope else instructions,
        version=version,
        log_level="WARNING",
    )
    for tool in offered:
        server.add_tool(tool.function, title=tool.title, annotations=_HINTS[tool.effect])
    for skill in skills:
        server.add_prompt(_prompt(skill))
    return server


def _prompt(skill: Skill) -> Prompt:
    """Return a skill as the assistant's program offers it to the person."""

    def ask(more: str = "") -> str:
        return skill.asked(visible(more))

    return Prompt.from_function(ask, name=skill.name, title=skill.does)
