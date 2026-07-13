"""
llama.cpp LLM Provider.

Thin wrapper over the OpenAI-compatible provider for a local llama.cpp server
(`llama-server --port 8080`). Behaviour is identical to OpenAILLMProvider — the
server speaks the OpenAI Chat Completions API — but it reports a local identity
so status/health surfaces show "llama.cpp (Local)" instead of "OpenAI".
"""

from .openai_provider import OpenAILLMProvider


class LlamaCppLLMProvider(OpenAILLMProvider):
    """Local llama.cpp server via its OpenAI-compatible endpoint."""

    @property
    def name(self) -> str:
        return "llamacpp"

    @property
    def display_name(self) -> str:
        return "llama.cpp (Local)"
