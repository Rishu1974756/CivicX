"""Modular government integration package re-exporting CivicX adapter abstractions."""

from app.authority.adapters.digit_pgr.adapter import DigitPgrAdapter
from app.authority.adapters.email_adapter.adapter import VerifiedEmailAdapter
from app.authority.adapters.swachhata.adapter import SwachhataAdapter
from app.authority.base_adapter import AuthorityAdapter, ConfigDrivenPortalHandoffAdapter
from app.authority.registry import AuthorityRegistry, build_default_registry

__all__ = [
    "AuthorityAdapter",
    "AuthorityRegistry",
    "ConfigDrivenPortalHandoffAdapter",
    "DigitPgrAdapter",
    "SwachhataAdapter",
    "VerifiedEmailAdapter",
    "build_default_registry",
]
