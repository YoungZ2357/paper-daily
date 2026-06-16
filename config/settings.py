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
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_EMPTY_RESULT_STRATEGY = "placeholder"  # "placeholder" | "skip"
DEFAULT_FILTER_MIN_SCORE = 1.0  # S4.1: weighted-score threshold
DEFAULT_SUMMARIZE_CONCURRENCY = 8  # S4.2: parallel per-paper LLM extraction
# S5: 长度档位 → top_n（每个用户按自己的档位收到不同篇数）。
DEFAULT_LENGTH_TIERS = {"brief": 5, "standard": 15, "comprehensive": 40}


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _strip_trailing_slash(url: str | None) -> str | None:
    return url.rstrip("/") if url else url


DEFAULT_CDN_BASE_URL = "https://novac2c.cdn.weixin.qq.com/c2c"


@dataclass
class Settings:
    """Resolved runtime configuration."""

    categories: list[str]
    keyword_groups: dict[str, list[str]]
    top_n: int = DEFAULT_TOP_N
    # S4.1 weighted filtering
    group_weights: dict[str, float] = field(default_factory=dict)
    keyword_weights: dict[str, float] = field(default_factory=dict)
    filter_min_score: float = DEFAULT_FILTER_MIN_SCORE
    # S5: per-user length tier -> top_n mapping
    length_tiers: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_LENGTH_TIERS))
    user_agent: str = DEFAULT_USER_AGENT
    data_dir: Path = DEFAULT_DATA_DIR
    empty_result_strategy: str = DEFAULT_EMPTY_RESULT_STRATEGY
    summarize_concurrency: int = DEFAULT_SUMMARIZE_CONCURRENCY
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

    # S6: self-service Web preference center
    pref_token_secret: str | None = None  # HMAC secret signing per-user tokens
    public_base_url: str | None = None    # e.g. https://prefs.example.com

    @property
    def prefs_web_enabled(self) -> bool:
        # Footer links / token signing only happen when both are configured.
        return bool(self.pref_token_secret and self.public_base_url)

    @property
    def email_enabled(self) -> bool:
        # S5: recipients moved per-user; the channel is "enabled" when SMTP is
        # configured. Whether a given user gets email depends on user.email.
        return bool(self.smtp_host and self.smtp_from)

    @property
    def ilink_enabled(self) -> bool:
        # S5: per-user routing uses user.ilink_user_id; the channel is enabled
        # when the ClawBot endpoint is configured.
        return bool(self.clawbot_api_url)

    def tier_top_n(self, length) -> int:
        """Resolve a LengthTier (or its str value) to a top_n cap."""
        key = getattr(length, "value", length)
        return self.length_tiers.get(key, self.length_tiers.get("standard", DEFAULT_TOP_N))


def load_settings(config_dir: Path = CONFIG_DIR) -> Settings:
    """Load .env + YAML config into a Settings object."""
    load_dotenv(PROJECT_ROOT / ".env")

    categories = _load_yaml(config_dir / "categories.yaml").get("categories", [])
    keywords_cfg = _load_yaml(config_dir / "keywords.yaml")
    keyword_groups = keywords_cfg.get("groups", {})
    group_weights = keywords_cfg.get("group_weights", {}) or {}
    keyword_weights = keywords_cfg.get("keyword_weights", {}) or {}
    # S5: recipients.yaml is retired; recipients are now per-user (data/users.jsonl).

    top_n_raw = os.getenv("PAPER_TOP_N")
    top_n = int(top_n_raw) if top_n_raw else DEFAULT_TOP_N

    min_score_raw = os.getenv("PAPER_FILTER_MIN_SCORE")
    filter_min_score = (
        float(min_score_raw)
        if min_score_raw
        else float(keywords_cfg.get("min_score", DEFAULT_FILTER_MIN_SCORE))
    )

    concurrency_raw = os.getenv("SUMMARIZE_CONCURRENCY")
    summarize_concurrency = (
        int(concurrency_raw) if concurrency_raw else DEFAULT_SUMMARIZE_CONCURRENCY
    )

    data_dir_raw = os.getenv("PAPER_DATA_DIR")
    data_dir = Path(data_dir_raw) if data_dir_raw else DEFAULT_DATA_DIR

    smtp_port_raw = os.getenv("SMTP_PORT")

    return Settings(
        categories=categories,
        keyword_groups=keyword_groups,
        top_n=top_n,
        group_weights=group_weights,
        keyword_weights=keyword_weights,
        filter_min_score=filter_min_score,
        summarize_concurrency=summarize_concurrency,
        user_agent=os.getenv("ARXIV_USER_AGENT", DEFAULT_USER_AGENT),
        data_dir=data_dir,
        empty_result_strategy=os.getenv(
            "EMPTY_RESULT_STRATEGY", DEFAULT_EMPTY_RESULT_STRATEGY
        ),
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
        pref_token_secret=os.getenv("PREF_TOKEN_SECRET"),
        public_base_url=_strip_trailing_slash(os.getenv("PUBLIC_BASE_URL")),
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


def build_user_notifiers(settings: Settings, user):
    """Construct the enabled delivery channels for ONE user (S5).

    A channel is included only when both the global config is present and the
    user has the matching address: email needs user.email, ilink needs
    user.ilink_user_id. Each user gets a single-recipient EmailNotifier
    (enables S6's per-user unsubscribe footer).
    """
    from digest.notifiers import EmailNotifier, IlinkNotifier

    notifiers: list[tuple[str, object]] = []
    if settings.email_enabled and user.email:
        notifiers.append((
            "email",
            EmailNotifier(
                host=settings.smtp_host,
                port=settings.smtp_port,
                user=settings.smtp_user,
                password=settings.smtp_password,
                sender=settings.smtp_from,
                recipients=[user.email],
            ),
        ))
    if settings.ilink_enabled and user.ilink_user_id:
        notifiers.append((
            "ilink",
            IlinkNotifier(
                base_url=settings.clawbot_api_url,
                token=settings.clawbot_api_token,
                to_user_id=user.ilink_user_id,
                context_token=settings.clawbot_context_token,
                cdn_base_url=settings.clawbot_cdn_base_url,
            ),
        ))
    return notifiers


def build_store(settings: Settings, user_id: str):
    """Construct a per-user JSONL Store under data/users/<user_id>/ (S5)."""
    from digest.store import Store

    base = settings.data_dir / "users" / user_id
    return Store(
        seen_path=base / "seen.jsonl",
        archive_dir=base / "archive",
    )


def build_user_store(settings: Settings):
    """Construct the UserStore backing data/users.jsonl (S5)."""
    from digest.users import UserStore

    return UserStore(settings.data_dir / "users.jsonl")
