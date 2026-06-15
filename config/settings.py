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


DEFAULT_CDN_BASE_URL = "https://novac2c.cdn.weixin.qq.com/c2c"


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

    # SMTP (S1)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    # ClawBot ilink (S1)
    clawbot_api_url: str | None = None
    clawbot_api_token: str | None = None
    clawbot_to_user_id: str | None = None
    clawbot_context_token: str | None = None
    clawbot_cdn_base_url: str = DEFAULT_CDN_BASE_URL

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_from and self.recipients)

    @property
    def ilink_enabled(self) -> bool:
        return bool(self.clawbot_api_url and self.clawbot_to_user_id)


def load_settings(config_dir: Path = CONFIG_DIR) -> Settings:
    """Load .env + YAML config into a Settings object."""
    load_dotenv(PROJECT_ROOT / ".env")

    categories = _load_yaml(config_dir / "categories.yaml").get("categories", [])
    keyword_groups = _load_yaml(config_dir / "keywords.yaml").get("groups", {})
    recipients = _load_yaml(config_dir / "recipients.yaml").get("recipients", [])

    top_n_raw = os.getenv("PAPER_TOP_N")
    top_n = int(top_n_raw) if top_n_raw else DEFAULT_TOP_N

    smtp_port_raw = os.getenv("SMTP_PORT")

    return Settings(
        categories=categories,
        keyword_groups=keyword_groups,
        recipients=recipients,
        top_n=top_n,
        user_agent=os.getenv("ARXIV_USER_AGENT", DEFAULT_USER_AGENT),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY"),
        deepseek_model=os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
        smtp_host=os.getenv("SMTP_HOST"),
        smtp_port=int(smtp_port_raw) if smtp_port_raw else 587,
        smtp_user=os.getenv("SMTP_USER"),
        smtp_password=os.getenv("SMTP_PASSWORD"),
        smtp_from=os.getenv("SMTP_FROM"),
        clawbot_api_url=os.getenv("CLAWBOT_API_URL"),
        clawbot_api_token=os.getenv("CLAWBOT_API_TOKEN"),
        clawbot_to_user_id=os.getenv("CLAWBOT_TO_USER_ID"),
        clawbot_context_token=os.getenv("CLAWBOT_CONTEXT_TOKEN"),
        clawbot_cdn_base_url=os.getenv("CLAWBOT_CDN_BASE_URL", DEFAULT_CDN_BASE_URL),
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


def build_notifiers(settings: Settings):
    """Construct the enabled delivery channels as (name, Notifier) pairs.

    A channel is included only when its required config is present, so a
    missing email/ilink config simply disables that channel rather than
    erroring the run.
    """
    from digest.notifiers import EmailNotifier, IlinkNotifier

    notifiers: list[tuple[str, object]] = []
    if settings.email_enabled:
        notifiers.append((
            "email",
            EmailNotifier(
                host=settings.smtp_host,
                port=settings.smtp_port,
                user=settings.smtp_user,
                password=settings.smtp_password,
                sender=settings.smtp_from,
                recipients=settings.recipients,
            ),
        ))
    if settings.ilink_enabled:
        notifiers.append((
            "ilink",
            IlinkNotifier(
                base_url=settings.clawbot_api_url,
                token=settings.clawbot_api_token,
                to_user_id=settings.clawbot_to_user_id,
                context_token=settings.clawbot_context_token,
                cdn_base_url=settings.clawbot_cdn_base_url,
            ),
        ))
    return notifiers
