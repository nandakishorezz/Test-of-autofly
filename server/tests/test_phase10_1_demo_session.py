"""
Phase 10.1 — Demo Mode session recovery regression tests.

Covers the fix for the failure diagnosed in
DEMO_MODE_FORENSIC_AUDIT/16_FAILURE_TRACE.md: a demo session (Role.DEMO_OPERATOR) is a
distinct credential class from a real paired session — it is issued only an
`access_token` cookie, never the `refresh_token`/`client_id` pair `/auth/refresh`
requires — and must never be routed through the real-session refresh/logout path.

These tests exercise the backend contract the frontend fix (web/src/services/api-client.ts,
web/src/hooks/use-auth.ts, web/src/features/auth/auth-screen.tsx,
web/src/components/layout/top-status-bar.tsx) relies on. The frontend interceptor logic
itself is not directly exercisable from a pytest/backend suite (no frontend test runner
is configured in web/package.json — confirmed during the audit); those points are covered
by the manual verification steps in this phase's completion notes instead.
"""
import secrets
import pytest
from fastapi.testclient import TestClient

from main import app
from config import settings
from services.auth_service import auth_service, Role
from services.agent_service import get_agent_service, DemoAgentService, RealAgentService
from mavlink.connection import drone_state


@pytest.fixture(autouse=True)
def isolated_auth_and_demo_state():
    """Snapshot and restore everything Demo Mode / auth mutate, so this module never
    bleeds state into other test modules run in the same pytest session."""
    orig_demo_mode = settings.DEMO_MODE
    orig_allow_demo = settings.ALLOW_DEMO_MODE
    orig_missions_dir = settings.MISSIONS_DIR
    orig_upload_dir = settings.UPLOAD_DIR
    orig_bootstrap_pin = auth_service.bootstrap_pin
    orig_registered_clients = dict(auth_service.registered_clients)

    settings.ALLOW_DEMO_MODE = True
    auth_service.active_sessions.clear()

    yield

    settings.DEMO_MODE = orig_demo_mode
    settings.ALLOW_DEMO_MODE = orig_allow_demo
    settings.MISSIONS_DIR = orig_missions_dir
    settings.UPLOAD_DIR = orig_upload_dir
    auth_service.active_sessions.clear()
    auth_service.bootstrap_pin = orig_bootstrap_pin
    auth_service.registered_clients = orig_registered_clients


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _enable_demo(client) -> str:
    res = client.post("/demo/enable")
    assert res.status_code == 200
    return res.json()["access_token"]


def _register_real_client(client_id: str, role: Role) -> tuple[str, str]:
    """Registers a real paired client directly (bypassing the PIN flow) and returns
    (access_token, refresh_token)."""
    refresh_token = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh_token),
        "role": role.value,
    }
    access_token = auth_service.login_with_refresh(client_id, refresh_token)
    assert access_token is not None
    return access_token, refresh_token


# 1. Demo mode can be enabled.
def test_demo_mode_can_be_enabled(client):
    assert settings.DEMO_MODE is False
    token = _enable_demo(client)
    assert token
    assert settings.DEMO_MODE is True


# 2. Demo session can authenticate.
def test_demo_session_can_authenticate_via_cookie(client):
    _enable_demo(client)
    # TestClient persists the Set-Cookie from /demo/enable automatically.
    res = client.get("/auth/me")
    assert res.status_code == 200
    assert res.json()["role"] == Role.DEMO_OPERATOR.value


# 3. /auth/me succeeds for a valid Demo session (via the Authorization header path too).
def test_auth_me_succeeds_for_valid_demo_session_via_bearer_header(client):
    token = _enable_demo(client)
    with TestClient(app) as bare_client:
        # Fresh client with no cookie jar — only the Authorization header carries the token.
        res = bare_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        assert res.json()["role"] == Role.DEMO_OPERATOR.value


# 4. A valid Demo session cannot use the normal refresh flow — this is *why* the
#    frontend must never call /auth/refresh for one (server/api/demo.py never issues
#    the refresh_token/client_id cookie pair /auth/refresh requires).
def test_demo_session_cannot_use_normal_refresh_flow(client):
    token = _enable_demo(client)
    # Even presenting the valid demo access_token as a Bearer header, /auth/refresh
    # only ever looks at the refresh_token/client_id cookies (server/api/auth.py:40-55),
    # which a demo session never has.
    res = client.post("/auth/refresh", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert "refresh" in res.json()["detail"].lower()


# 5. A 401 from an authenticated Demo request must not be conflated with a dead
#    real-session refresh path: the backend must give a consistent, reliable signal
#    (401 on /auth/me) once a demo token is truly gone, which is the oracle the
#    frontend's interceptor now checks before declaring Demo Mode expired.
def test_invalidated_demo_token_401s_consistently_across_endpoints(client):
    token = _enable_demo(client)
    # Simulate the token becoming invalid server-side (e.g. expiry) without a restart.
    auth_service.active_sessions.pop(token, None)

    res_me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_me.status_code == 401

    res_telemetry = client.get("/telemetry", headers={"Authorization": f"Bearer {token}"})
    assert res_telemetry.status_code == 401


# 6. Real paired-session 401 + refresh behavior is unchanged by this fix.
def test_real_session_401_and_refresh_still_work(client):
    access, refresh = _register_real_client("test_real_client", Role.FLIGHT_OPERATOR)

    # Expire the access token to force a 401 on a protected route.
    auth_service.active_sessions[access].expires_at = 0
    res = client.get("/diagnostics", cookies={"access_token": access})
    assert res.status_code == 401

    # The real refresh path (client_id + refresh_token cookies) must still work.
    res = client.post(
        "/auth/refresh",
        cookies={"client_id": "test_real_client", "refresh_token": refresh},
    )
    assert res.status_code == 200
    assert "access_token" in res.cookies


# 7. Invalid Demo session is detected correctly.
def test_invalid_demo_session_detected(client):
    res = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert res.status_code == 401


# 8. Backend restart (in-memory session store wiped) is detectable as "session gone",
#    not silently treated as valid — this is the precondition for the frontend showing
#    "Demo Session Expired" instead of "Device Pairing".
def test_backend_restart_invalidates_demo_session(client):
    token = _enable_demo(client)
    res = client.get("/auth/me")
    assert res.status_code == 200

    # A real process restart empties this exact in-memory dict
    # (server/services/auth_service.py:37 — no persistence).
    auth_service.active_sessions.clear()

    res_after = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_after.status_code == 401


# 9. Re-entering Demo Mode creates a new, independently valid session.
def test_reentering_demo_mode_creates_new_valid_session(client):
    first_token = _enable_demo(client)
    auth_service.active_sessions.clear()  # simulate restart / expiry of the first one

    with TestClient(app) as fresh_client:
        second_token = _enable_demo(fresh_client)
        assert second_token != first_token

        res = fresh_client.get("/auth/me", headers={"Authorization": f"Bearer {second_token}"})
        assert res.status_code == 200
        assert res.json()["role"] == Role.DEMO_OPERATOR.value


# 10. Demo session cannot invoke real MAVLink commands — the routing decision is
#     process-global on settings.DEMO_MODE, unaffected by this phase's changes.
def test_demo_mode_routes_to_demo_agent_service():
    settings.DEMO_MODE = True
    assert isinstance(get_agent_service(), DemoAgentService)

    settings.DEMO_MODE = False
    assert isinstance(get_agent_service(), RealAgentService)


# 11. Demo mission commands still route through DemoAgentService with zero MAVLink
#     dependency (works with no physical Pixhawk attached, as in this test environment).
def test_demo_agent_service_has_no_mavlink_dependency():
    demo_agent = DemoAgentService()
    try:
        token_conn = demo_agent.connect()
        assert token_conn == "demo://simulation"
        assert drone_state.connected is True

        assert demo_agent.arm() is True
        assert drone_state.armed is True
    finally:
        demo_agent.disconnect()
        assert drone_state.connected is False


# 12/13. TopStatusBar's Demo indicator reading session state (not the process-global
#        settings.DEMO_MODE flag via /health) and clearing on expiry are frontend-only
#        concerns (web/src/components/layout/top-status-bar.tsx) with no frontend test
#        runner configured in this repo (web/package.json has no vitest/jest). Covered
#        by manual verification instead — see this phase's completion notes.


# 14. Disconnect (logout) clears session state, for both real and Demo sessions.
def test_logout_clears_session(client):
    token = _enable_demo(client)
    assert token in auth_service.active_sessions

    res = client.post("/auth/logout")
    assert res.status_code == 200
    assert token not in auth_service.active_sessions

    res_after = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_after.status_code == 401


# 15. Demo Mode never touches the real bootstrap PIN / registered-client roster —
#     recovering from an expired Demo session must never require it.
def test_demo_enable_never_touches_bootstrap_pin_or_registered_clients(client):
    auth_service.bootstrap_pin = "UNTOUCHED_PIN"
    auth_service.registered_clients = {"someone": {"role": Role.ADMIN.value}}

    _enable_demo(client)
    with TestClient(app) as second_client:
        _enable_demo(second_client)

    assert auth_service.bootstrap_pin == "UNTOUCHED_PIN"
    assert auth_service.registered_clients == {"someone": {"role": Role.ADMIN.value}}
