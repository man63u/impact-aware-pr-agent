from __future__ import annotations

from dataclasses import dataclass, field
import os


@dataclass(frozen=True)
class AppConfig:
    """Runtime knobs kept in one place for future integrations."""

    deepseek_api_key: str | None = field(
        default_factory=lambda: os.getenv("DEEPSEEK_API_KEY")
    )
    deepseek_base_url: str = "https://api.deepseek.com"
    allow_external_code_sharing: bool = False
    ignored_dirs: set[str] = field(
        default_factory=lambda: {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
    )
    high_risk_path_keywords: tuple[str, ...] = (
        "payment",
        "auth",
        "security",
        "order",
        "checkout",
        "config",
    )


DEFAULT_CONFIG = AppConfig()
