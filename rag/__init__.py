"""Compatibility wrapper for the legacy RAG package."""

from .pipeline import chat, chat_stream

__all__ = ["chat", "chat_stream"]
