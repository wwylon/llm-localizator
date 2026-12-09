"""The MCP server registers every tool with a description, parameter descriptions and all four hints.

MCP directory scores (Glama's tool definition quality score) read exactly these fields.
"""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("mcp")
pytestmark = pytest.mark.slow

from llm_localizator.mcp.server import build_server  # noqa: E402
from llm_localizator.ops.agent_mcp import MCP_TOOLS  # noqa: E402

HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
WRITERS = {"request_localization", "localize_due", "agent_backlog"}


def _tools():
    server = build_server()
    result = asyncio.run(server.list_tools())
    return getattr(result, "tools", result)


def test_every_dispatched_tool_is_registered():
    assert {t.name for t in _tools()} == set(MCP_TOOLS)


def test_descriptions_parameters_and_hints():
    for tool in _tools():
        desc = tool.description or ""
        assert len(desc) > 80 and "Returns" in desc, tool.name
        props = (getattr(tool, "inputSchema", None) or getattr(tool, "input_schema"))["properties"]
        for pname, schema in props.items():
            assert schema.get("description"), f"{tool.name}.{pname}"
        hints = tool.annotations.model_dump(by_alias=True)
        for hint in HINTS:
            assert isinstance(hints[hint], bool), f"{tool.name} {hint}"
        assert hints["readOnlyHint"] is (tool.name not in WRITERS), tool.name
        assert hints["destructiveHint"] is False, tool.name
