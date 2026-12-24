from __future__ import annotations

import time
from datetime import timedelta
from types import SimpleNamespace

from open_admin.core.security import (
    LOGIN_ATTEMPT_CACHE_MAX,
    LOGIN_RATE_CACHE_MAX,
    LOGIN_RATE_LIMIT_SECONDS,
    LOGIN_STATE_CLEANUP_INTERVAL_SECONDS,
    maybe_cleanup_login_state,
    prune_login_state,
)
from open_admin.core.utils import now


def _state():
    return SimpleNamespace(
        login_attempts={},
        login_rate={},
        login_state_cleanup_at=0.0,
    )


def test_prune_login_state_removes_expired_and_preserves_active():
    settings = SimpleNamespace(login_lock_minutes=5)
    state = _state()
    current = now()
    state.login_attempts = {
        "stale": {"failures": 2, "locked_until": None, "last_attempt": current - timedelta(minutes=20)},
        "recent": {"failures": 2, "locked_until": None, "last_attempt": current - timedelta(minutes=1)},
        "locked": {
            "failures": 10,
            "locked_until": current + timedelta(minutes=3),
            "last_attempt": current - timedelta(minutes=30),
        },
    }
    mono = time.monotonic()
    state.login_rate = {
        "old-ip": [mono - LOGIN_RATE_LIMIT_SECONDS - 5],
        "active-ip": [mono - 5, mono - 1],
    }

    prune_login_state(state, settings, current=current, current_mono=mono)

    assert set(state.login_attempts) == {"recent", "locked"}
    assert set(state.login_rate) == {"active-ip"}
    assert len(state.login_rate["active-ip"]) == 2


def test_prune_login_state_enforces_capacity_limits():
    settings = SimpleNamespace(login_lock_minutes=5)
    state = _state()
    current = now()
    recent = current - timedelta(seconds=1)
    state.login_attempts = {
        f"u{i}": {"failures": 1, "locked_until": None, "last_attempt": recent}
        for i in range(LOGIN_ATTEMPT_CACHE_MAX + 5)
    }
    mono = time.monotonic()
    state.login_rate = {
        f"ip{i}": [mono] for i in range(LOGIN_RATE_CACHE_MAX + 5)
    }

    prune_login_state(state, settings, current=current, current_mono=mono)

    assert len(state.login_attempts) == LOGIN_ATTEMPT_CACHE_MAX
    assert len(state.login_rate) == LOGIN_RATE_CACHE_MAX
    assert "u0" not in state.login_attempts
    assert "ip0" not in state.login_rate
    assert f"u{LOGIN_ATTEMPT_CACHE_MAX - 1}" in state.login_attempts


def test_maybe_cleanup_login_state_is_throttled():
    settings = SimpleNamespace(login_lock_minutes=5)
    state = _state()
    state.login_attempts["stale"] = {
        "failures": 1,
        "locked_until": None,
        "last_attempt": now() - timedelta(minutes=20),
    }
    state.login_state_cleanup_at = time.monotonic()

    maybe_cleanup_login_state(state, settings)
    assert "stale" in state.login_attempts

    state.login_state_cleanup_at = (
        time.monotonic() - LOGIN_STATE_CLEANUP_INTERVAL_SECONDS - 1
    )
    maybe_cleanup_login_state(state, settings)
    assert "stale" not in state.login_attempts
