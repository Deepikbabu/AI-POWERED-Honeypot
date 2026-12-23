"""Settings and config-file loaders."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    store_dir: Path = field(default_factory=lambda: Path(os.environ.get("HONEYPOT_STORE_DIR", ROOT / "data" / "store")))
    config_dir: Path = field(default_factory=lambda: ROOT / "config")
    # Demo switch: lets an investigator approve their OWN plan. Default off. Every use is audit-flagged.
    allow_self_approval: bool = field(default_factory=lambda: os.environ.get("ALLOW_SELF_APPROVAL", "false").lower() == "true")
    # Secret shared with the conversation bot (header X-Service-Token). Not set = the bot endpoints refuse everyone.
    bot_service_token: str | None = field(default_factory=lambda: os.environ.get("BOT_SERVICE_TOKEN") or None)
    conversation_dir: Path = field(default_factory=lambda: Path(os.environ.get("HONEYPOT_CONVERSATION_DIR", ROOT / "data" / "synthetic" / "conversations")))


@dataclass
class ConfigData:
    capabilities: dict
    prohibited: list[str]
    common_domains: set[str]
    districts: list[str]


def load_config(config_dir: Path) -> ConfigData:
    caps = yaml.safe_load((config_dir / "platform_capabilities.yaml").read_text(encoding="utf-8"))["platforms"]
    prohibited = yaml.safe_load((config_dir / "prohibited_actions.yaml").read_text(encoding="utf-8"))["prohibited"]
    districts = yaml.safe_load((config_dir / "districts.yaml").read_text(encoding="utf-8"))["districts"]
    domains = {ln.strip().lower() for ln in (config_dir / "common_domains.txt").read_text(encoding="utf-8").splitlines()
               if ln.strip() and not ln.lstrip().startswith("#")}
    return ConfigData(capabilities=caps, prohibited=list(prohibited), common_domains=domains, districts=list(districts))
