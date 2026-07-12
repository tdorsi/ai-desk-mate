"""
Dialogue Manager: Maintains conversation history and context.

Handles storing messages, managing context window limits,
and providing the conversation state to the LLM provider.
"""

import logging
from typing import Optional

from ..models.schemas import ChatMessage

logger = logging.getLogger(__name__)


class DialogueManager:
    """
    Manages conversation history and state.
    
    Maintains a rolling window of messages, respecting the configured
    maximum history length to prevent context overflow.
    """

    def __init__(self, max_history: int = 50, system_prompt: str = ""):
        self._history: list[ChatMessage] = []
        self._max_history = max_history
        self._system_prompt = system_prompt

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @system_prompt.setter
    def system_prompt(self, value: str):
        self._system_prompt = value

    @property
    def history(self) -> list[ChatMessage]:
        return self._history.copy()

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        self._history.append(ChatMessage(role=role, content=content))
        # Trim history if it exceeds the maximum
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

    def get_messages_for_llm(self) -> list[dict]:
        """
        Get the full message list formatted for the LLM API.
        Includes the system prompt as the first message.
        """
        messages = []
        if self._system_prompt:
            messages.append({"role": "system", "content": self._system_prompt})
        for msg in self._history:
            messages.append({"role": msg.role, "content": msg.content})
        return messages

    def clear_history(self) -> None:
        """Clear all conversation history."""
        self._history.clear()
        logger.info("Conversation history cleared")

    def get_last_n_messages(self, n: int) -> list[ChatMessage]:
        """Get the last N messages from history."""
        return self._history[-n:] if n > 0 else []

    def set_max_history(self, max_history: int) -> None:
        """Update the maximum history length."""
        self._max_history = max_history
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
