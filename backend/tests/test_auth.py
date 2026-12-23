"""Supabase Auth: token verification on the server and per-user access."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app import settings
from app.db import SessionLocal, User

from .conftest import auth, make_token

API = "/api/v1"


def me(client, token):
    return client.get(f"{API}/auth/me", headers=auth(token))


def test_valid_token_creates_profile_from_signup_details(client):
    r = me(client, make_token("New.User@Example.com", user_metadata={"name": "דנה", "phone": "052-1234567"}))
    assert r.status_code == 200
    assert r.json() | {"id": 0} == {"id": 0, "name": "דנה", "email": "new.user@example.com", "phone": "052-1234567",
                                   "role": "customer"}


def test_same_supabase_user_maps_to_same_row(client):
    sub = "11111111-2222-3333-4444-555555555555"
    first = me(client, make_token("same@example.com", sub=sub)).json()
    again = me(client, make_token("same@example.com", sub=sub)).json()
    assert first["id"] == again["id"]


@pytest.mark.parametrize("bad", [
    {"exp": int(time.time()) - 120},                      # expired
    {"aud": "anon"},                                      # not a user session token
    {"iss": "https://other-project.supabase.co/auth/v1"},  # another Supabase project
    {"role": "anon"},
    {"is_anonymous": True},                               # anonymous sign-in
])
def test_rejects_invalid_claims(client, bad):
    assert me(client, make_token("x@example.com", **bad)).status_code == 401


def test_rejects_token_without_email(client):
    assert me(client, make_token("")).status_code == 401


def test_rejects_token_signed_with_another_key(client):
    other = ec.generate_private_key(ec.SECP256R1())
    assert me(client, make_token("x@example.com", key=other)).status_code == 401
    assert me(client, make_token("x@example.com", kid="unknown")).status_code == 401


def test_rejects_shared_secret_and_unsigned_tokens(client):
    now = int(time.time())
    claims = {"sub": "s", "email": "x@example.com", "aud": "authenticated", "iss": settings.SUPABASE_JWT_ISSUER,
              "role": "authenticated", "iat": now, "exp": now + 600}
    hs = jwt.encode(claims, "a-guessed-shared-secret-of-32-bytes!!", algorithm="HS256", headers={"kid": "test-key"})
    unsigned = jwt.encode(claims, None, algorithm="none", headers={"kid": "test-key"})
    for token in (hs, unsigned, "not-a-jwt"):
        assert me(client, token).status_code == 401


def test_no_token_is_401_on_protected_routes(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/orders").status_code == 401


def test_metadata_cannot_grant_admin(client):
    token = make_token("sneaky@example.com", user_metadata={"name": "x", "role": "admin"},
                       app_metadata={"role": "admin"})
    assert me(client, token).json()["role"] == "customer"
    assert client.get(f"{API}/admin/orders", headers=auth(token)).status_code == 403


def test_admin_email_gets_admin_role(client, admin_headers):
    assert client.get(f"{API}/auth/me", headers=admin_headers).json()["role"] == "admin"
    assert client.get(f"{API}/admin/orders", headers=admin_headers).status_code == 200


def test_customer_cannot_use_admin_routes(client, customer):
    for path in ("/admin/orders", "/admin/customers", "/admin/rules/pricing", "/admin/materials"):
        assert client.get(API + path, headers=customer).status_code == 403


def test_users_see_only_their_own_designs_and_orders(client):
    a, b = auth(make_token("owner-a@example.com")), auth(make_token("owner-b@example.com"))
    conf = client.post(f"{API}/configurations", json={"category": "wardrobe"}, headers=a).json()
    order = client.post(f"{API}/configurations/{conf['id']}/submit", headers=a).json()

    assert client.get(f"{API}/configurations/{conf['id']}", headers=b).status_code == 404
    assert client.post(f"{API}/configurations/{conf['id']}/save", headers=b).status_code == 404
    assert client.get(f"{API}/orders/{order['id']}", headers=b).status_code == 404
    assert client.post(f"{API}/orders/{order['id']}/payment-link", headers=b).status_code == 404
    assert client.get(f"{API}/orders", headers=b).json() == []
    assert all(c["id"] != conf["id"] for c in client.get(f"{API}/configurations", headers=b).json())
    assert client.get(f"{API}/orders/{order['id']}", headers=a).status_code == 200


def test_existing_row_is_linked_by_email(client):
    with SessionLocal() as db:
        db.add(User(email="legacy@example.com", name="ותיק", phone="", password_hash="scrypt$x$y", role="customer"))
        db.commit()
    r = me(client, make_token("legacy@example.com"))
    assert r.json()["name"] == "ותיק"


def test_profile_update(client):
    token = make_token("profile@example.com")
    r = client.patch(f"{API}/auth/me", json={"name": "שם חדש", "phone": "03-1234567"}, headers=auth(token))
    assert r.status_code == 200 and r.json()["name"] == "שם חדש"
    assert client.patch(f"{API}/auth/me", json={"name": "x", "phone": "abc"}, headers=auth(token)).status_code == 422


def test_public_auth_config_has_no_secrets(client):
    body = client.get(f"{API}/auth/config").json()
    assert body == {"supabase_url": "https://test-project.supabase.co", "publishable_key": "sb_publishable_test"}


def test_old_password_endpoints_are_gone(client):
    assert client.post(f"{API}/auth/login", json={"email": "a@b.co", "password": "x"}).status_code in (404, 405)
    assert client.post(f"{API}/auth/register", json={}).status_code in (404, 405)


def test_jwks_client_uses_its_own_ca_bundle(monkeypatch):
    # python.org builds on macOS have no system CAs; without certifi every key fetch (so every sign-in) fails
    from app import security
    monkeypatch.setattr(security, "_jwks", None)
    client = security.jwks_client()
    assert client.ssl_context is not None and client.ssl_context.verify_mode.name == "CERT_REQUIRED"
