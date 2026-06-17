from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AppConfig:
    """Runtime knobs kept in one place for future integrations."""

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
