"""Adapter registry facade for civic grievance integrations."""

from app.authority.registry import AuthorityRegistry, build_default_registry

__all__ = ["AuthorityRegistry", "build_default_registry"]
