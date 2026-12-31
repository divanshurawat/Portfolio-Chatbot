import os
import json
from typing import Any, Iterator

import httpx
from google import genai
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/readonly"
MAX_TOOL_STEPS = 4


class GitHubMCPClient:
    def __init__(self, github_pat: str | None = None, url: str = GITHUB_MCP_URL):
        self.github_pat = github_pat or os.getenv("GITHUB_PAT")
        self.url = url
        self._cached_gemini_tools: list[dict[str, Any]] | None = None

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.github_pat}",
            "X-MCP-Readonly": "true",
            "X-MCP-Toolsets": "repos",
        }

    @staticmethod
    def _mcp_tool_to_gemini_declaration(tool: Any) -> dict[str, Any]:
        schema = tool.input_schema or {"type": "object", "properties": {}}
        return {
            "type": "function",
            "name": tool.name,
            "description": tool.description or f"GitHub MCP tool: {tool.name}",
            "parameters": schema,
        }

    async def get_gemini_tools(self) -> list[dict[str, Any]]:
        if self._cached_gemini_tools is not None:
            return self._cached_gemini_tools

        if not self.github_pat:
            return []

        try:
            async with httpx.AsyncClient(
                headers=self._headers(),
                timeout=httpx.Timeout(12.0, connect=5.0),
            ) as http_client:
                async with streamable_http_client(self.url, http_client=http_client) as (
                    read_stream,
                    write_stream,
                ):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        tools_response = await session.list_tools()
                        self._cached_gemini_tools = [
                            self._mcp_tool_to_gemini_declaration(t)
                            for t in tools_response.tools
                        ]
                        return self._cached_gemini_tools
        except Exception as exc:
            print(f"[GitHub MCP] Unavailable ({exc}). Continuing with profile.md only.")
            return []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        async with httpx.AsyncClient(
            headers=self._headers(),
            timeout=httpx.Timeout(12.0, connect=5.0),
        ) as http_client:
            async with streamable_http_client(self.url, http_client=http_client) as (
                read_stream,
                write_stream,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.call_tool(name, arguments or {})
                    parts: list[str] = []
                    for block in result.content:
                        if hasattr(block, "text") and block.text:
                            parts.append(block.text)
                        else:
                            parts.append(json.dumps(block.model_dump(), default=str))
                    output = "\n".join(parts).strip()
                    return output[:12000] if output else "No data returned."

    async def chat_with_github_mcp(
        self,
        client: genai.Client,
        system_instruction: str,
        conversation_input: str,
        model: str = "gemini-3.5-flash-lite",
    ) -> str:
        # 1. Try loading MCP tools (returns [] instantly on timeout/error)
        tools = await self.get_gemini_tools()

        create_kwargs: dict[str, Any] = {
            "model": model,
            "system_instruction": system_instruction,
            "input": conversation_input,
            "generation_config": {"temperature": 0.3, "max_output_tokens": 1200},
        }
        if tools:
            create_kwargs["tools"] = tools

        interaction = client.interactions.create(**create_kwargs)

        # 2. Only run the tool-calling loop if tools were actually attached
        if tools:
            for _ in range(MAX_TOOL_STEPS):
                function_calls = [
                    out
                    for out in (getattr(interaction, "outputs", None) or [])
                    if getattr(out, "type", None) == "function_call"
                ]
                if not function_calls:
                    break

                tool_results = []
                for fc in function_calls:
                    try:
                        raw_result = await self.call_tool(fc.name, fc.arguments or {})
                        tool_results.append(
                            {
                                "type": "function_result",
                                "name": fc.name,
                                "call_id": fc.id,
                                "result": {"output": raw_result},
                            }
                        )
                    except Exception as exc:
                        tool_results.append(
                            {
                                "type": "function_result",
                                "name": fc.name,
                                "call_id": fc.id,
                                "result": {
                                    "error": f"GitHub unavailable ({exc}). Answer using profile.md instead."
                                },
                            }
                        )

                interaction = client.interactions.create(
                    model=model,
                    system_instruction=system_instruction,
                    input=tool_results,
                    previous_interaction_id=interaction.id,
                    tools=tools,
                    generation_config={"temperature": 0.3, "max_output_tokens": 1200},
                )

        text_chunks = [
            out.text
            for out in (getattr(interaction, "outputs", None) or [])
            if getattr(out, "type", None) == "text" and getattr(out, "text", None)
        ]
        return "\n".join(text_chunks).strip()


def stream_text_chunks(text: str, chunk_size: int = 24) -> Iterator[str]:
    for i in range(0, len(text), chunk_size):
        yield text[i : i + chunk_size]