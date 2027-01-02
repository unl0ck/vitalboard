import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD
from tests.helpers import new_token, sign_in, sign_up
from vitalboard.config import get_settings


def test_health_and_security_headers(app_client: TestClient) -> None:
    response = app_client.get("/api/health")
    assert response.json() == {"status": "ok"}
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"


def test_everything_private_needs_a_login(app_client: TestClient) -> None:
    for path in ("/api/me", "/api/me/sessions", "/api/me/passkeys", "/api/admin/users"):
        assert app_client.get(path).status_code == 401, path


def test_sign_up_login_logout(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    assert app_client.get("/api/me").json()["username"] == "anna"
    assert app_client.post("/api/auth/logout").status_code == 204
    assert app_client.get("/api/me").status_code == 401
    assert sign_in(app_client, "ANNA ") == 200
    assert sign_in(app_client, "anna", "falsch") == 401


def test_logout_ends_the_session_on_the_server(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    stolen = app_client.cookies["session"]
    app_client.post("/api/auth/logout")
    app_client.cookies.set("session", stolen)
    assert app_client.get("/api/me").status_code == 401


def test_invite_works_once(app_client: TestClient) -> None:
    body = {
        "token": new_token(app_client),
        "username": "anna",
        "display_name": "Anna",
        "password": PASSWORD,
    }
    assert app_client.post("/api/auth/invite/accept", json=body).status_code == 200
    body["username"] = "ben"
    assert app_client.post("/api/auth/invite/accept", json=body).status_code == 404


def test_weak_password_and_taken_name(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    body = {"token": new_token(app_client), "username": "Anna", "display_name": "A"}
    weak = app_client.post("/api/auth/invite/accept", json={**body, "password": "kurz"})
    assert weak.status_code == 422
    taken = app_client.post("/api/auth/invite/accept", json={**body, "password": PASSWORD})
    assert taken.status_code == 409


def test_failed_logins_are_throttled(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    assert [sign_in(app_client, "anna", "falsch") for _ in range(6)] == [401] * 5 + [429]
    assert sign_in(app_client, "anna") == 429


def test_foreign_origin_is_refused(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    for headers in ({"origin": "https://boese.example"}, {"sec-fetch-site": "cross-site"}):
        assert app_client.post("/api/auth/logout", headers=headers).status_code == 403
    assert app_client.get("/api/me").status_code == 200


def test_password_change_ends_other_sessions(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    other = app_client.cookies["session"]
    assert sign_in(app_client, "anna") == 200
    body = {"current_password": "falsch", "new_password": "ganz-neues-passwort"}
    assert app_client.post("/api/me/password", json=body).status_code == 403
    body["current_password"] = PASSWORD
    assert app_client.post("/api/me/password", json=body).status_code == 204
    assert app_client.get("/api/me").status_code == 200
    app_client.cookies.clear()
    app_client.cookies.set("session", other)
    assert app_client.get("/api/me").status_code == 401


def test_sessions_belong_to_their_user(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    session_id = app_client.get("/api/me/sessions").json()[0]["id"]
    anna = app_client.cookies["session"]
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    app_client.delete(f"/api/me/sessions/{session_id}")
    app_client.cookies.clear()
    app_client.cookies.set("session", anna)
    assert app_client.get("/api/me").status_code == 200


def test_admin_manages_users(app_client: TestClient) -> None:
    sign_up(app_client, "erste")
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert app_client.get("/api/admin/users").status_code == 403
    app_client.cookies.clear()
    sign_up(app_client, "chefin", is_admin=True)
    users = {u["username"]: u for u in app_client.get("/api/admin/users").json()}
    chefin, ben = users["chefin"]["id"], users["ben"]["id"]

    erste = users["erste"]["id"]
    assert app_client.delete(f"/api/admin/users/{erste}").status_code == 204

    # Der letzte Admin bleibt.
    assert app_client.delete(f"/api/admin/users/{chefin}").status_code == 409
    demote = app_client.patch(f"/api/admin/users/{chefin}", json={"is_admin": False})
    assert demote.status_code == 409

    assert app_client.patch(f"/api/admin/users/{ben}", json={"is_active": False}).is_success
    admin = app_client.cookies["session"]
    assert sign_in(app_client, "ben") == 401
    app_client.cookies.set("session", admin)
    assert app_client.delete(f"/api/admin/users/{ben}").status_code == 204


def test_reset_link_sets_a_new_password(app_client: TestClient) -> None:
    sign_up(app_client, "ben")
    app_client.cookies.clear()
    sign_up(app_client, "chefin", is_admin=True)
    ben = next(u for u in app_client.get("/api/admin/users").json() if u["username"] == "ben")
    link = app_client.post(f"/api/admin/users/{ben['id']}/reset-link").json()["url"]
    token = link.split("#")[1]
    app_client.cookies.clear()
    info = app_client.post("/api/auth/invite", json={"token": token})
    assert info.json() == {"username": "ben"}
    body = {"token": token, "password": "ganz-neues-passwort"}
    assert app_client.post("/api/auth/invite/accept", json=body).status_code == 200
    assert sign_in(app_client, "ben") == 401
    assert sign_in(app_client, "ben", "ganz-neues-passwort") == 200


def test_passkey_options(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    wrong = app_client.post("/api/me/passkeys/options", json={"password": "falsch"})
    assert wrong.status_code == 403
    options = app_client.post("/api/me/passkeys/options", json={"password": PASSWORD}).json()
    assert options["options"]["rp"]["id"] == "localhost"
    body = {"flow_id": options["flow_id"], "credential": {"id": "AAAA"}, "name": "Test"}
    assert app_client.post("/api/me/passkeys", json=body).status_code == 400
    # Auch nach einem Fehlversuch ist die Challenge verbraucht.
    assert "abgelaufen" in app_client.post("/api/me/passkeys", json=body).json()["detail"]


def setup_account(client: TestClient, username: str) -> int:
    body = {"username": username, "display_name": username, "password": PASSWORD}
    return client.post("/api/auth/setup", json=body).status_code


def test_first_account_without_link_is_admin(app_client: TestClient) -> None:
    assert app_client.get("/api/auth/config").json()["setup"] is True
    old_link = new_token(app_client, is_admin=True)
    assert setup_account(app_client, "anna") == 201
    assert app_client.get("/api/me").json()["is_admin"] is True
    assert app_client.get("/api/auth/config").json()["setup"] is False
    app_client.cookies.clear()
    assert setup_account(app_client, "fremd") == 409
    assert app_client.post("/api/auth/invite", json={"token": old_link}).status_code == 404


def test_first_account_via_plain_invite_is_admin_too(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    assert app_client.get("/api/me").json()["is_admin"] is True
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert app_client.get("/api/me").json()["is_admin"] is False


def test_password_length_is_configurable(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert app_client.get("/api/auth/config").json()["min_password_length"] == 8
    body = {"username": "anna", "display_name": "Anna", "password": "kurz123"}
    assert app_client.post("/api/auth/setup", json=body).status_code == 422
    monkeypatch.setattr(get_settings(), "min_password_length", 4)
    assert app_client.post("/api/auth/setup", json=body | {"password": "abc"}).status_code == 422
    assert app_client.post("/api/auth/setup", json=body | {"password": "1234"}).status_code == 201
