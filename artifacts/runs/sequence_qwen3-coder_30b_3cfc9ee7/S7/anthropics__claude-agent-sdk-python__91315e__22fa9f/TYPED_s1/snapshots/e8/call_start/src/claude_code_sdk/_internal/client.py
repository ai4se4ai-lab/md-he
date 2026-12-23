"""Internal client implementation."""

from collections.abc import AsyncIterable, AsyncIterator
from typing import Any

from ..types import ClaudeCodeOptions, Message
from .message_parser import parse_message
from .transport.subprocess_cli import SubprocessCLITransport


class InternalClient:
    """Internal client implementation."""

    def __init__(self) -> None:
        """Initialize the internal client."""

    async def process_query(
        self, prompt: str | AsyncIterable[dict[str, Any]], options: ClaudeCodeOptions
    ) -> AsyncIterator[Message]:
        """Process a query through transport."""

        transport = SubprocessCLITransport(
            prompt=prompt, options=options, close_stdin_after_prompt=True
        )

        try:
            await transport.connect()

            # Ensure we're getting an async iterator from receive_messages
            messages_iter = transport.receive_messages()
            if hasattr(messages_iter, '__aiter__'):
                async for data in messages_iter:
                    yield parse_message(data)
            else:
                # Fallback for when it's a coroutine that needs to be awaited
                async for data in await messages_iter:
                    yield parse_message(data)

        finally:
            await transport.disconnect()
