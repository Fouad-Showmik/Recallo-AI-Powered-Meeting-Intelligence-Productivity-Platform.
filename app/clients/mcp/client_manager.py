
from contextlib import AsyncExitStack
from uuid import UUID

import httpx2

from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.core.config import settings
from app.core.mcp_auth import create_mcp_identity_headers


class MCPClientManager:
    """
    Manages the lifecycle of the Recallo MCP client.

    Supports:
    - Streamable HTTP connections
    - Authenticated user context
    - Approved action context
    - Tool discovery and execution
    - Resource and prompt retrieval
    - Automatic asynchronous cleanup
    """

    def __init__(
        self,
        user_id: UUID | None = None,
        approved_actions: set[str] | None = None,
    ):
        self._client: Client | None = None
        self._stack: AsyncExitStack | None = None

        self._user_id = user_id
        self._approved_actions = approved_actions or set()

        if self._approved_actions and not user_id:
            raise ValueError(
                "An authenticated user is required for approved actions."
            )

    # --------------------------------------------------
    # Async context manager
    # --------------------------------------------------

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.close()
        return False

    # --------------------------------------------------
    # Connection management
    # --------------------------------------------------

    async def connect(self):

        if self._client is not None:
            return

        stack = AsyncExitStack()
        await stack.__aenter__()

        try:
            headers: dict[str, str] = {}

            # In production, internal MCP calls pass through the same origin
            # gate as public requests. This header is never sent to browsers.
            proxy_secret = settings.api_proxy_secret.get_secret_value()
            if proxy_secret:
                headers["X-Recallo-Proxy-Secret"] = proxy_secret

            if self._user_id:
                headers.update(
                    create_mcp_identity_headers(
                        user_id=self._user_id,
                        approved_actions=self._approved_actions,
                    )
                )

            http_client = httpx2.AsyncClient(
                headers=headers,
                timeout=httpx2.Timeout(
                    30,
                    read=300,
                ),
            )

            # Register HTTP client cleanup.
            await stack.enter_async_context(http_client)

            # Create Streamable HTTP transport.
            transport = streamable_http_client(
                settings.mcp_server_url,
                http_client=http_client,
            )

            # Initialize MCP client.
            self._client = await stack.enter_async_context(
                Client(transport)
            )

            # Verify MCP server connectivity.
            await self._client.list_tools()

            # Save resource stack after successful connection.
            self._stack = stack

        except Exception:
            await stack.aclose()
            self._client = None
            self._stack = None
            raise

    # --------------------------------------------------
    # Tool discovery
    # --------------------------------------------------

    async def list_tools(self):

        if self._client is None:
            raise RuntimeError(
                "MCP client is not connected."
            )

        result = await self._client.list_tools()

        return result.tools

    async def list_prompts(self):
        """List prompt definitions registered by the MCP server."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        result = await self._client.list_prompts()
        return result.prompts

    async def list_resources(self):
        """List static resources registered by the MCP server."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        result = await self._client.list_resources()
        return result.resources

    async def list_resource_templates(self):
        """List parameterized resource templates registered by the MCP server."""

        if self._client is None:
            raise RuntimeError("MCP client is not connected.")

        result = await self._client.list_resource_templates()
        return result.resource_templates

    # --------------------------------------------------
    # Tool execution
    # --------------------------------------------------

    async def call_tool(
        self,
        name: str,
        arguments: dict | None = None,
    ):

        if self._client is None:
            raise RuntimeError(
                "MCP client is not connected."
            )

        result = await self._client.call_tool(
            name,
            arguments or {},
        )

        # Return the complete result for error inspection.
        return result

    # --------------------------------------------------
    # Resource retrieval
    # --------------------------------------------------

    async def read_resource(self, uri: str):

        if self._client is None:
            raise RuntimeError(
                "MCP client is not connected."
            )

        return await self._client.read_resource(uri)

    # --------------------------------------------------
    # Prompt retrieval
    # --------------------------------------------------

    async def render_prompt(
        self,
        name: str,
        arguments: dict[str, str] | None = None,
    ):

        if self._client is None:
            raise RuntimeError(
                "MCP client is not connected."
            )

        return await self._client.get_prompt(
            name,
            arguments or {},
        )

    # --------------------------------------------------
    # Cleanup
    # --------------------------------------------------

    async def close(self):

        if self._stack is not None:
            await self._stack.aclose()

        self._client = None
        self._stack = None
