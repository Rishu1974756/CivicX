"""CPGRAMS national grievance portal handoff facade."""

from pathlib import Path

from app.authority.base_adapter import ConfigDrivenPortalHandoffAdapter


def build_cpgrams_adapter() -> ConfigDrivenPortalHandoffAdapter:
    cfg = Path(__file__).resolve().parents[1] / "authority" / "adapters" / "cpgrams" / "config.json"
    return ConfigDrivenPortalHandoffAdapter(cfg)


__all__ = ["ConfigDrivenPortalHandoffAdapter", "build_cpgrams_adapter"]
