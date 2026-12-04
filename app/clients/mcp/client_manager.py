from contextlib import AsyncExitStack
from typing import Any

from mcp import Client

from app.core.config import settings


class MCPClientManager:

    def __init__(self):
        self._client: Client | None = None
        self._stack: AsyncExitStack | None = None

    async def connect(self) -> None:
        """
        Connect to the Recallo MCP server using Streamable HTTP.
        """

        if self._client is not None:
            return

        stack = AsyncExitStack()
        await stack.__aenter__()

        try:
            self._client = await stack.enter_async_context(
                Client(settings.mcp_server_url)
            )

            # Verify that the server is responding.
            await self._client.list_tools()

            self._stack = stack

        except Exception:
            await stack.aclose()
            self._client = None
            raise

    async def list_tools(self) -> list[Any]:
        """Discover available MCP tools."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        result = await self._client.list_tools()

        return result.tools

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> Any:
        """Execute an MCP tool."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        return await self._client.call_tool(
            name,
            arguments or {},
        )

    async def read_resource(self, uri: str) -> Any:
        """Read an MCP resource."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        return await self._client.read_resource(uri)

    async def render_prompt(
        self,
        name: str,
        arguments: dict[str, str] | None = None,
    ) -> Any:
        """Retrieve a rendered MCP prompt."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        return await self._client.get_prompt(
            name,
            arguments or {},
        )

    async def close(self) -> None:
        """Close the MCP connection."""

        if self._stack is not None:
            await self._stack.aclose()

        self._client = None
        self._stack = None
