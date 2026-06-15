"""Configuration loading and dependency factories.

Single place that reads env + YAML and constructs injected dependencies
(LLM, source, ...). Graph logic must not read env directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

CONFIG_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CONFIG_DIR.parent

DEFAULT_USER_AGENT = "paper-daily/0.1 (+https://arxiv.org)"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"
DEFAULT_TOP_N = 30


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@dataclass
class Settings:
    """Resolved runtime configuration."""

    categories: list[str]
    keyword_groups: dict[str, list[str]]
    recipients: list[str] = field(default_factory=list)
    top_n: int = DEFAULT_TOP_N
    user_agent: str = DEFAULT_USER_AGENT
    deepseek_api_key: str | None = None
    deepseek_model: str = DEFAULT_DEEPSEEK_MODEL


def load_settings(config_dir: Path = CONFIG_DIR) -> Settings:
    """Load .env + YAML config into a Settings object."""
    load_dotenv(PROJECT_ROOT / ".env")

    categories = _load_yaml(config_dir / "categories.yaml").get("categories", [])
    keyword_groups = _load_yaml(config_dir / "keywords.yaml").get("groups", {})
    recipients = _load_yaml(config_dir / "recipients.yaml").get("recipients", [])

    top_n_raw = os.getenv("PAPER_TOP_N")
    top_n = int(top_n_raw) if top_n_raw else DEFAULT_TOP_N

    return Settings(
        categories=categories,
        keyword_groups=keyword_groups,
        recipients=recipients,
        top_n=top_n,
        user_agent=os.getenv("ARXIV_USER_AGENT", DEFAULT_USER_AGENT),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY"),
        deepseek_model=os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
    )


def build_llm(settings: Settings):
    """Construct the DeepSeek chat model.

    `thinking disabled` avoids `reasoning_content` triggering 400 in some
    structured-output paths (see PRD §4.1).
    """
    from langchain_deepseek import ChatDeepSeek

    if not settings.deepseek_api_key:
        raise ValueError("DEEPSEEK_API_KEY 未设置（在 .env 中配置）")

    return ChatDeepSeek(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        temperature=0,
        extra_body={"thinking": {"type": "disabled"}},
    )
