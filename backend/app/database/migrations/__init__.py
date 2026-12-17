"""Backward-compatible, idempotent MongoDB schema migrations for CivicX."""

from app.database.migrations.manager import run_all_migrations

__all__ = ["run_all_migrations"]
