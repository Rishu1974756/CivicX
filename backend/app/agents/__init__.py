"""LangGraph-based Agentic AI workflows for CivicX (lazily exported)."""

from typing import Any


def __getattr__(name: str) -> Any:
    if name in {
        "ALLOWED_EMAIL_TYPES",
        "EmailAnalysisResult",
        "GmailBackgroundMonitor",
        "run_gmail_tracking_cycle",
    }:
        from app.agents import gmail_tracking_agent

        return getattr(gmail_tracking_agent, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ALLOWED_EMAIL_TYPES",
    "EmailAnalysisResult",
    "GmailBackgroundMonitor",
    "run_gmail_tracking_cycle",
]
