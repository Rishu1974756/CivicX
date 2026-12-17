from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from app.authority.base_adapter import AuthorityAdapter, ConfigDrivenPortalHandoffAdapter
from app.authority.schemas import AuthorityMetadata
from app.core.config import Settings
from app.core.exceptions import NotFoundError, ValidationError


class AuthorityRegistry:
    """Central registry of verified authority adapter plugins."""

    def __init__(self) -> None:
        self._adapters: Dict[str, AuthorityAdapter] = {}

    def register(self, adapter: AuthorityAdapter) -> None:
        meta = adapter.metadata
        if not meta.authority_id or not meta.authority_name:
            raise ValidationError("Authority metadata must define authority_id and authority_name.")
        if not meta.supported_sectors:
            raise ValidationError(f"Authority '{meta.authority_id}' must define at least one supported sector.")
        if not meta.official_portal_url.startswith(("http://", "https://")):
            raise ValidationError(f"Authority '{meta.authority_id}' has invalid official_portal_url.")
        self._adapters[meta.authority_id] = adapter

    def get(self, authority_id: str) -> AuthorityAdapter:
        adapter = self._adapters.get(authority_id)
        if not adapter:
            raise NotFoundError(f"Authority '{authority_id}' is not registered.")
        return adapter

    def list_adapters(self) -> List[AuthorityAdapter]:
        return list(self._adapters.values())

    def list_metadata(self, settings: Optional[Settings] = None) -> List[Dict]:
        items: List[Dict] = []
        for adapter in sorted(self._adapters.values(), key=lambda a: (-a.metadata.priority, a.metadata.authority_name)):
            meta: AuthorityMetadata = adapter.metadata
            payload = meta.model_dump(mode="json")
            payload["configured"] = adapter.is_configured(settings) if settings else True
            items.append(payload)
        return items

    def load_config_only_directory(self, directory: Path) -> int:
        """
        Discover and register any standalone JSON-configured portal-handoff authorities
        without requiring Python code changes.
        """
        loaded = 0
        if not directory.exists():
            return 0
        for cfg in sorted(directory.glob("*.json")):
            adapter = ConfigDrivenPortalHandoffAdapter(cfg)
            self.register(adapter)
            loaded += 1
        return loaded


def build_default_registry() -> AuthorityRegistry:
    """Create and populate the default authority registry from built-in and config adapters."""
    from app.authority.adapters.digit_pgr.adapter import DigitPgrAdapter
    from app.authority.adapters.swachhata.adapter import SwachhataAdapter

    adapters_dir = Path(__file__).resolve().parent / "adapters"
    registry = AuthorityRegistry()

    registry.register(SwachhataAdapter())
    registry.register(DigitPgrAdapter())
    for subdir in ("ap_cdma", "cpgrams"):
        cfg = adapters_dir / subdir / "config.json"
        if cfg.exists():
            registry.register(ConfigDrivenPortalHandoffAdapter(cfg))

    registry.load_config_only_directory(adapters_dir / "future_authorities")
    return registry


@lru_cache(maxsize=1)
def get_cached_default_registry() -> AuthorityRegistry:
    """Return process-cached default authority registry to avoid re-reading JSON configs per request."""
    return build_default_registry()
