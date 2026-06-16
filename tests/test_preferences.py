"""PreferenceStore.apply: validation, status changes, persistence."""

import pytest

from digest.preferences import (
    MAX_KEYWORDS,
    PreferenceError,
    PreferenceStore,
    UnknownUserError,
)
from digest.schemas import LengthTier, PreferenceCommand, UserProfile
from digest.users import UserStore


def _seed(tmp_path):
    store = UserStore(tmp_path / "users.jsonl")
    store.save_all([
        UserProfile(
            user_id="alice",
            email="alice@example.com",
            keywords=["agent"],
            length=LengthTier.standard,
            self_service=True,
            created_date="2026-06-01",
            updated_date="2026-06-01",
        )
    ])
    return store


def test_set_keywords_persists_and_bumps_date(tmp_path):
    store = _seed(tmp_path)
    prefs = PreferenceStore(store)
    prefs.apply(
        PreferenceCommand(user_id="alice", action="set_keywords",
                          keywords=["rl", " agentic "]),
        today="2026-06-16",
    )
    # Reload from a fresh store to prove it hit disk.
    reloaded = {u.user_id: u for u in UserStore(tmp_path / "users.jsonl").load_all()}
    assert reloaded["alice"].keywords == ["rl", "agentic"]  # trimmed
    assert reloaded["alice"].updated_date == "2026-06-16"


def test_set_keywords_over_limit_rejected(tmp_path):
    prefs = PreferenceStore(_seed(tmp_path))
    too_many = [f"k{i}" for i in range(MAX_KEYWORDS + 1)]
    with pytest.raises(PreferenceError):
        prefs.apply(PreferenceCommand(user_id="alice", action="set_keywords",
                                      keywords=too_many))


def test_set_length_applies_valid_tier(tmp_path):
    prefs = PreferenceStore(_seed(tmp_path))
    prefs.apply(PreferenceCommand(user_id="alice", action="set_length",
                                  length="comprehensive"))
    assert prefs.get("alice").length == LengthTier.comprehensive


def test_invalid_length_tier_rejected_by_command(tmp_path):
    # The LengthTier enum is enforced at the command boundary (pydantic), so a
    # bad tier never reaches apply. Documents that contract.
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        PreferenceCommand(user_id="alice", action="set_length", length="enormous")


def test_unsubscribe_then_resubscribe(tmp_path):
    prefs = PreferenceStore(_seed(tmp_path))
    prefs.apply(PreferenceCommand(user_id="alice", action="unsubscribe"))
    assert prefs.get("alice").status == "unsubscribed"
    prefs.apply(PreferenceCommand(user_id="alice", action="resubscribe"))
    assert prefs.get("alice").status == "active"


def test_unknown_action_rejected(tmp_path):
    prefs = PreferenceStore(_seed(tmp_path))
    with pytest.raises(PreferenceError):
        prefs.apply(PreferenceCommand(user_id="alice", action="drop_table"))


def test_unknown_user_rejected(tmp_path):
    prefs = PreferenceStore(_seed(tmp_path))
    with pytest.raises(UnknownUserError):
        prefs.apply(PreferenceCommand(user_id="nobody", action="unsubscribe"))
