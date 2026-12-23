"""View-only share links (TASKS.md #10)."""
from datetime import datetime, timedelta

from app import sharing
from app.db import SessionLocal, ShareLink, now

from .conftest import auth, make_token
from .test_flow import API, change, new_design


def share(client, conf, headers):
    return client.post(f"{API}/configurations/{conf['id']}/share", headers=headers)


def test_guest_shares_and_link_shows_the_current_version_read_only(client):
    conf = new_design(client)
    g = {"X-Guest-Token": conf["guest_token"]}
    r = share(client, conf, g)
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    assert token != conf["guest_token"]

    view = client.get(f"{API}/shared/{token}")
    assert view.status_code == 200
    assert view.headers["cache-control"] == "no-store"
    body = view.json()
    assert body["data"] == conf["data"] and body["shared_by"] is None
    assert body["quote"] == conf["quote"]  # same server-side price as the designer shows
    assert not {"id", "guest_token", "owner_id", "version"} & body.keys()

    # Live: a change made after sharing shows up through the same link.
    assert change(client, conf, "set_dimensions", {"height": 2500}, g).status_code == 200
    assert client.get(f"{API}/shared/{token}").json()["data"]["height"] == 2500


def test_share_token_grants_no_access_to_the_design(client):
    conf = new_design(client)
    token = share(client, conf, {"X-Guest-Token": conf["guest_token"]}).json()["token"]
    as_guest = {"X-Guest-Token": token}
    assert client.get(f"{API}/configurations/{conf['id']}", headers=as_guest).status_code == 404
    assert change(client, conf, "set_dimensions", {"height": 2500}, as_guest).status_code == 404
    assert share(client, conf, as_guest).status_code == 404
    assert client.delete(f"{API}/configurations/{conf['id']}/share", headers=as_guest).status_code == 404


def test_new_link_replaces_the_old_one_and_revoke_stops_it(client):
    conf = new_design(client)
    g = {"X-Guest-Token": conf["guest_token"]}
    first = share(client, conf, g).json()["token"]
    second = share(client, conf, g).json()["token"]
    assert client.get(f"{API}/shared/{first}").status_code == 404
    assert client.get(f"{API}/shared/{second}").status_code == 200
    assert client.get(f"{API}/configurations/{conf['id']}/share", headers=g).json()["active"] is True

    assert client.delete(f"{API}/configurations/{conf['id']}/share", headers=g).json() == {"active": False, "expires_at": None}
    gone = client.get(f"{API}/shared/{second}")
    assert gone.status_code == 404 and gone.json()["code"] == "share_not_found"


def test_link_expires_after_the_set_number_of_days(client):
    conf = new_design(client)
    r = share(client, conf, {"X-Guest-Token": conf["guest_token"]}).json()
    left = datetime.fromisoformat(r["expires_at"]) - now()
    assert timedelta(days=13, hours=23) < left <= timedelta(days=14)

    with SessionLocal() as db:
        link = db.query(ShareLink).filter(ShareLink.token_hash == sharing._hash(r["token"])).one()
        assert link.token_hash != r["token"]  # only the hash is stored
        link.expires_at = now() - timedelta(seconds=1)
        db.commit()
    assert client.get(f"{API}/shared/{r['token']}").status_code == 404


def test_signed_in_owner_shares_with_first_name_and_others_cannot(client, admin_headers):
    owner = auth(make_token("sharer@example.com", user_metadata={"name": "גיא ארז"}))
    conf = new_design(client, owner)
    token = share(client, conf, owner).json()["token"]
    assert client.get(f"{API}/shared/{token}").json()["shared_by"] == "גיא"

    stranger = auth(make_token("stranger@example.com"))
    assert share(client, conf, stranger).status_code == 404
    # An admin can open every design but does not share a customer's.
    assert share(client, conf, admin_headers).status_code == 403


def test_unknown_or_malformed_token(client):
    assert client.get(f"{API}/shared/not-a-real-token").status_code == 404
    assert client.get(f"{API}/shared/{'x' * 500}").status_code == 404
