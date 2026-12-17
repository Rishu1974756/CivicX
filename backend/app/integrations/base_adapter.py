"""Standardized base adapter exports matching civic grievance integration contract."""

from app.authority.base_adapter import AuthorityAdapter, ConfigDrivenPortalHandoffAdapter

GovernmentAdapter = AuthorityAdapter

__all__ = ["AuthorityAdapter", "GovernmentAdapter", "ConfigDrivenPortalHandoffAdapter"]
