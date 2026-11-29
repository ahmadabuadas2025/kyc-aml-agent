"""Tracing with Langfuse (open source LLM observability). Optional: no keys = no-op.

A trace shows every step of a request: which node ran, the prompt, the model output,
latency, tokens and cost. You need it to debug agents ("why did it escalate?").

    @traced("triage")             -> a span around a function
    langgraph_callbacks()         -> LangChain callback: every LangGraph node becomes a span
"""
import functools
import os
from collections.abc import Callable
from typing import Any


def enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def traced(name: str, as_type: str = "span") -> Callable:
    def deco(fn: Callable) -> Callable:
        if not enabled():
            return fn
        from langfuse import observe

        return functools.wraps(fn)(observe(name=name, as_type=as_type)(fn))
    return deco


def langgraph_callbacks() -> list[Any]:
    if not enabled():
        return []
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler()]
