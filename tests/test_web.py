"""Web preference center: token gating, CSRF, GET-safe / POST-mutates."""

import pytest
from fastapi.testclient import TestClient

from config.settings import Settings
from digest import tokens
from digest.schemas import LengthTier, UserProfile
from digest.users import UserStore
from web.app import create_app
from web.security import issue_csrf

SECRET = "web-test-secret"


def _profile(user_id, *, self_service=True, status="active"):
    return UserProfile(
        user_id=user_id,
        email=f"{user_id}@example.com",
        keywords=["agent"],
        length=LengthTier.standard,
        self_service=self_service,
        status=status,
        created_date="2026-06-01",
        updated_date="2026-06-01",
    )


@pytest.fixture
def env(tmp_path):
    store = UserStore(tmp_path / "users.jsonl")
    store.save_all([
        _profile("alice", self_service=True),
        _profile("gated", self_service=False),
    ])
    settings = Settings(
        categories=[],
        keyword_groups={},
        data_dir=tmp_path,
        pref_token_secret=SECRET,
        public_base_url="https://prefs.example.com",
    )
    client = TestClient(create_app(settings))
    return client, store


def _token(user_id):
    return tokens.sign(user_id, SECRET)


# --------------------------- gating ---------------------------

def test_invalid_token_rejected(env):
    client, _ = env
    assert client.get("/prefs?token=garbage").status_code == 404


def test_whitelisted_token_renders_prefilled(env):
    client, _ = env
    r = client.get(f"/prefs?token={_token('alice')}")
    assert r.status_code == 200
    assert "agent" in r.text  # current keyword prefilled


def test_non_whitelisted_user_rejected_even_with_valid_token(env):
    client, _ = env
    # 'gated' has a perfectly valid signed token but self_service=False.
    assert client.get(f"/prefs?token={_token('gated')}").status_code == 404


# --------------------------- GET is safe ---------------------------

def test_get_does_not_mutate(env):
    client, store = env
    before = {u.user_id: u.model_dump() for u in store.load_all()}
    client.get(f"/prefs?token={_token('alice')}")
    client.get(f"/unsubscribe?token={_token('alice')}")
    after = {u.user_id: u.model_dump() for u in store.load_all()}
    assert before == after


# --------------------------- POST /prefs + CSRF ---------------------------

def test_post_prefs_without_csrf_rejected(env):
    client, store = env
    r = client.post("/prefs", data={
        "token": _token("alice"), "csrf_token": "", "length": "brief",
        "keywords": "rl",
    })
    assert r.status_code == 400
    assert store.load_all()[0].keywords == ["agent"]  # unchanged


def test_post_prefs_with_csrf_mutates(env):
    client, store = env
    r = client.post("/prefs", data={
        "token": _token("alice"),
        "csrf_token": issue_csrf("alice", SECRET),
        "keywords": "rl\ndiffusion",
        "length": "comprehensive",
    })
    assert r.status_code == 200
    saved = {u.user_id: u for u in store.load_all()}["alice"]
    assert saved.keywords == ["rl", "diffusion"]
    assert saved.length == LengthTier.comprehensive


def test_post_prefs_tampered_length_rejected(env):
    client, store = env
    r = client.post("/prefs", data={
        "token": _token("alice"),
        "csrf_token": issue_csrf("alice", SECRET),
        "keywords": "rl",
        "length": "enormous",  # not a valid tier
    })
    assert r.status_code == 400
    # Nothing persisted (the set_keywords step also rolled into the same submit;
    # we assert the length stayed at its seeded value).
    assert {u.user_id: u for u in store.load_all()}["alice"].length == LengthTier.standard


# --------------------------- unsubscribe ---------------------------

def test_post_unsubscribe_sets_status(env):
    client, store = env
    # One-click: no CSRF token in the body (RFC 8058 MUA POST).
    r = client.post("/unsubscribe", data={"token": _token("alice")})
    assert r.status_code == 200
    assert {u.user_id: u for u in store.load_all()}["alice"].status == "unsubscribed"


def test_unsubscribe_get_does_not_change_state(env):
    client, store = env
    client.get(f"/unsubscribe?token={_token('alice')}")
    assert {u.user_id: u for u in store.load_all()}["alice"].status == "active"
