"""Channel-agnostic preference mutation core (S6).

`PreferenceStore.apply` is the single place that validates a PreferenceCommand,
mutates the user's profile, and persists it via UserStore (which already does a
locked atomic rewrite). The Web form is just one frontend; a future
conversational / CLI frontend reuses the exact same function (see
tasks/07-S6 §3, §70).
"""

from __future__ import annotations

from datetime import date

from .schemas import LengthTier, PreferenceCommand, UserProfile
from .users import UserStore

# Validation bounds for user-supplied keywords.
MAX_KEYWORDS = 20
MAX_KEYWORD_LEN = 64

_VALID_ACTIONS = {"set_keywords", "set_length", "unsubscribe", "resubscribe"}


class PreferenceError(ValueError):
    """Domain error: invalid command or unknown user (safe to show to user)."""


class UnknownUserError(PreferenceError):
    """The command's user_id has no matching profile."""


class PreferenceStore:
    """Apply preference changes against the shared users.jsonl via UserStore."""

    def __init__(self, user_store: UserStore) -> None:
        self._users = user_store

    def get(self, user_id: str) -> UserProfile:
        """Load one profile by id, or raise UnknownUserError."""
        for u in self._users.load_all():
            if u.user_id == user_id:
                return u
        raise UnknownUserError("用户不存在")

    def apply(self, cmd: PreferenceCommand, *, today: str | None = None) -> UserProfile:
        """Validate, mutate, persist. Returns the updated profile.

        先落盘后回显：only a successful return means the change is durable.
        """
        if cmd.action not in _VALID_ACTIONS:
            raise PreferenceError(f"未知操作：{cmd.action}")

        user = self.get(cmd.user_id)

        if cmd.action == "set_keywords":
            user.keywords = _validate_keywords(cmd.keywords)
        elif cmd.action == "set_length":
            user.length = _validate_length(cmd.length)
        elif cmd.action == "unsubscribe":
            user.status = "unsubscribed"
        elif cmd.action == "resubscribe":
            user.status = "active"

        user.updated_date = today or date.today().isoformat()
        self._users.upsert(user)
        return user


def _validate_keywords(keywords: list[str] | None) -> list[str]:
    if keywords is None:
        raise PreferenceError("缺少关键词")
    cleaned = [k.strip() for k in keywords if k and k.strip()]
    if len(cleaned) > MAX_KEYWORDS:
        raise PreferenceError(f"关键词最多 {MAX_KEYWORDS} 条")
    for k in cleaned:
        if len(k) > MAX_KEYWORD_LEN:
            raise PreferenceError(f"单条关键词不得超过 {MAX_KEYWORD_LEN} 字符")
    return cleaned


def _validate_length(length: LengthTier | str | None) -> LengthTier:
    if length is None:
        raise PreferenceError("缺少长度档位")
    try:
        return LengthTier(getattr(length, "value", length))
    except ValueError:
        raise PreferenceError(f"非法长度档位：{length}") from None
