import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["RATE_LIMIT_PER_MINUTE"] = "10000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from somewhere_api.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def H(token):
    return {"X-Device-Token": token}


ONBOARD = {
    "alias": "Juno", "adult_confirmed": True, "age": 23, "show_age": True, "country": "united states", "city": "san francisco",
    "university": "university of san francisco", "languages": ["english"], "artists": ["wave to earth", "Slowdive", "lamp", "a band nobody knows"],
    "tracks": [{"artist": "slowdive", "title": "when the sun hits"}], "listen_times": ["after midnight"], "listener_type": "i listen based on my mood",
    "looking_for": ["new friends", "someone with similar taste"], "color": "green", "discovery_consent": True,
}


def test_health_and_stats(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["ok"]
    assert "x-request-id" in r.headers
    s = client.get("/api/v1/stats").json()
    assert s["simulated_listeners"] >= 1000 and s["artists"] == 500 and s["tracks"] == 2000


def test_anonymous_network_is_demo(client):
    r = client.get("/api/v1/network?limit=40")
    body = r.json()
    assert r.status_code == 200 and body["viewer"] == "demo-you"
    assert body["nodes"][0]["is_viewer"] and len(body["nodes"]) == 40
    ids = {n["id"] for n in body["nodes"]}
    assert all(e["source"] in ids and e["target"] in ids for e in body["edges"])
    assert body["nodes"][1]["rank"] == 1 and body["nodes"][1]["id"] == "demo-mei"


def test_similarity_timeline_coincidences(client):
    sim = client.get("/api/v1/connections/demo-mei/similarity").json()
    assert 0 < sim["similarity"] <= 1 and sim["coverage"] == 1.0
    assert sim["explanation"]["sentences"] and sim["disclaimer"]
    tl = client.get("/api/v1/connections/demo-mei/timeline").json()
    assert tl["has_history"] and tl["links"]
    co = client.get("/api/v1/connections/demo-mei/coincidences").json()
    assert co["available"] and co["observed"] >= 8 and co["observed"] > co["expected_by_chance"]
    path = client.get("/api/v1/connections/demo-mei/path").json()
    assert path["hops"] and path["path"][0]["label"] == "you"


def test_unknown_listener_404_and_error_shape(client):
    r = client.get("/api/v1/connections/nobody/similarity")
    assert r.status_code == 404
    err = r.json()["error"]
    assert err["code"] == 404 and err["request_id"]


def test_onboarding_requires_adult(client):
    assert client.post("/api/v1/onboarding", json=ONBOARD | {"adult_confirmed": False}).status_code == 403
    r = client.post("/api/v1/onboarding", json=ONBOARD | {"age": 16})
    assert r.status_code == 422 and r.json()["error"]["fields"]


def test_onboarding_flow_and_privacy(client):
    r = client.post("/api/v1/onboarding", json=ONBOARD)
    assert r.status_code == 201, r.text
    body = r.json()
    token = body["token"]
    assert body["user"]["profile"]["alias"] == "juno"
    assert body["reveal"] and body["reveal"][0]["explanation"]["sentences"]
    me = client.get("/api/v1/me", headers=H(token)).json()
    assert "a band nobody knows" in me["preferences"]["artists"]
    assert client.get("/api/v1/network", headers=H(token)).json()["viewer"] == me["id"]
    # without discovery consent nobody can open your profile
    other = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "kit", "discovery_consent": False}).json()
    assert client.get(f"/api/v1/connections/{other['user']['id']}/similarity", headers=H(token)).status_code == 404
    assert client.get(f"/api/v1/connections/{me['id']}/similarity", headers=H(other["token"])).status_code == 200
    assert client.patch("/api/v1/me", headers=H(token), json={"bio": "late night walks"}).json()["profile"]["bio"] == "late night walks"
    exp = client.get("/api/v1/me/export", headers=H(token)).json()
    assert exp["consents"] and "token_hash" not in str(exp)
    assert client.delete("/api/v1/me", headers=H(token)).status_code == 204
    assert client.get("/api/v1/me", headers=H(token)).status_code == 401
    assert client.get(f"/api/v1/connections/{me['id']}/similarity", headers=H(other["token"])).status_code == 404


def test_demo_postcards_block_report(client):
    tok = client.post("/api/v1/demo/start").json()["token"]
    inbox = client.get("/api/v1/postcards?box=inbox", headers=H(tok)).json()["items"]
    assert len(inbox) == 2 and all(p["simulated"] for p in inbox)
    target = inbox[0]["other"]["id"]
    sent = client.post("/api/v1/postcards", headers=H(tok), json={"recipient_id": target, "body": "hi from sf"})
    assert sent.status_code == 201 and sent.json()["recipient_is_simulated"]
    assert client.post("/api/v1/postcards", headers=H(tok), json={"recipient_id": target, "body": "hi again"}).status_code == 201
    stranger = client.get("/api/v1/recommendations?k=5", headers=H(tok)).json()["items"][-1]["user"]["id"]
    assert client.post("/api/v1/postcards", headers=H(tok), json={"recipient_id": stranger, "body": "one"}).status_code == 201
    assert client.post("/api/v1/postcards", headers=H(tok), json={"recipient_id": stranger, "body": "two"}).status_code == 409
    bad = client.post("/api/v1/postcards", headers=H(tok), json={"recipient_id": target, "body": "x", "link": "https://evil.example"})
    assert bad.status_code == 422
    assert client.patch(f"/api/v1/postcards/{inbox[0]['id']}", headers=H(tok), json={"status": "accepted"}).json()["status"] == "accepted"
    assert any(c["status"] == "mutual" for c in client.get("/api/v1/archive", headers=H(tok)).json()["connections"])
    assert client.post("/api/v1/block", headers=H(tok), json={"target_id": target}).status_code == 201
    assert client.get(f"/api/v1/connections/{target}/similarity", headers=H(tok)).status_code == 404
    ids = [i["user"]["id"] for i in client.get("/api/v1/recommendations?k=20", headers=H(tok)).json()["items"]]
    assert target not in ids
    assert client.post("/api/v1/report", headers=H(tok), json={"target_id": stranger, "reason": "spam"}).status_code == 201
    assert client.patch("/api/v1/me", headers=H(tok), json={"discoverable": True}).status_code == 400


def test_midnight_radio(client):
    tok = client.post("/api/v1/demo/start").json()["token"]
    live = client.get("/api/v1/sessions/live").json()
    assert live["count"] >= 150 and live["simulated"] == live["count"]
    hot = live["points"][-1]  # a simulated listener on the demo persona's top track
    s = client.post("/api/v1/sessions", headers=H(tok), json={"artist": hot["artist_name"], "title": hot["track_title"], "mood": "calm"}).json()
    sid = s["session"]["session_id"]
    same = client.get(f"/api/v1/sessions/matches?session_id={sid}&mode=same_song", headers=H(tok)).json()["items"]
    assert len(same) >= 3 and all(m["track_title"] == hot["track_title"] for m in same)
    for mode in ("same_artist", "same_frequency", "same_mood", "after_midnight", "somewhere_else", "surprise"):
        assert client.get(f"/api/v1/sessions/matches?session_id={sid}&mode={mode}", headers=H(tok)).status_code == 200, mode
    assert client.post(f"/api/v1/sessions/{sid}/heartbeat", headers=H(tok)).json()["alive"]
    assert client.delete(f"/api/v1/sessions/{sid}", headers=H(tok)).status_code == 204
    assert client.get(f"/api/v1/sessions/matches?session_id={sid}&mode=same_song", headers=H(tok)).status_code == 404


def test_imports_preview_commit_delete(client):
    tok = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "imp"}).json()["token"]
    csv = (
        "endTime,artistName,trackName,msPlayed,ip_addr\n"
        "2025-09-01 01:10,wave to earth,seasons,200000,1.2.3.4\n"
        "2025-09-01 01:10,wave to earth,seasons,200000,1.2.3.4\n"
        "2025-09-02 02:00,lamp,last train at 25 o'clock,5000,1.2.3.4\n"
        "not a date,lamp,x,200000,1.2.3.4\n"
        "2025-10-03 23:00,slowdive,alison,240000,1.2.3.4\n"
        "2025-11-03 23:00,hyukoh,tomboy,240000,1.2.3.4\n"
    )
    files = {"file": ("history.csv", csv, "text/csv")}
    pv = client.post("/api/v1/imports", headers=H(tok), files=files, data={"commit": "false"}).json()
    st = pv["stats"]
    assert st["total"] == 6 and st["valid"] == 3 and st["duplicates"] == 1
    assert st["invalid"] == {"played under 30 seconds": 1, "unreadable timestamp": 1}
    assert "ip_addr" in st["ignored_fields"]
    assert pv["preview"][0]["played_at"].startswith("2025-09-01T09:10")  # local sf time -> utc
    cm = client.post("/api/v1/imports", headers=H(tok), files=files, data={"commit": "true"}).json()
    assert cm["stats"]["added"] == 3
    assert client.post("/api/v1/imports", headers=H(tok), files=files, data={"commit": "true"}).json()["stats"]["added"] == 0
    dna = client.get("/api/v1/dna", headers=H(tok)).json()
    assert dna["source"] == "history" and dna["total_events"] == 3
    assert client.delete(f"/api/v1/imports/{cm['id']}", headers=H(tok)).status_code == 204
    assert client.get(f"/api/v1/imports/{cm['id']}", headers=H(tok)).status_code == 404


def test_explorer_dna_daily_campus_catalog(client):
    a = client.post("/api/v1/explorer/simulate", json={"weights": {"artist": 1, "rare": 0, "history": 0, "habits": 0, "genre": 0, "prefs": 0}, "k": 8}).json()
    b = client.post("/api/v1/explorer/simulate", json={"weights": {"artist": 0, "rare": 0, "history": 0, "habits": 1, "genre": 0, "prefs": 0}, "k": 8}).json()
    assert len(a["items"]) == 8 and a["weights"]["artist"] == 1.0
    assert [i["user"]["id"] for i in a["items"]] != [i["user"]["id"] for i in b["items"]]
    d = client.get("/api/v1/dna").json()
    assert d["archetype"]["label"] and len(d["hours"]) == 24
    d1 = client.get("/api/v1/recommendations/daily").json()["item"]["user"]["id"]
    assert d1 == client.get("/api/v1/recommendations/daily").json()["item"]["user"]["id"]
    for mode in ("rare", "opposites"):
        assert client.get(f"/api/v1/recommendations?mode={mode}&k=5").json()["items"]
    camp = client.get("/api/v1/campus").json()
    assert camp["universities"] and camp["verified"] is False
    assert client.get(f"/api/v1/campus/members?university={camp['universities'][0]['name']}").json()["items"]
    assert any(x["name"] == "wave to earth" for x in client.get("/api/v1/catalog/artists?q=wave").json()["items"])


def test_websocket_presence(client):
    with client.websocket_connect("/ws/presence") as ws:
        ws.send_text('{"type":"ping"}')
        msg = ws.receive_json()
        assert msg["type"] == "count" and msg["listeners"] >= 150


def test_wrapped_demo_card_and_board(client):
    me = client.get("/api/v1/wrapped/me").json()
    assert me["editable"] is False and me["card"]["user"]["id"] == "demo-you" and me["card"]["simulated"]
    m = client.get("/api/v1/wrapped/matches").json()
    kinds = {(i["card"]["user"]["id"], i["kind"]) for i in m["items"]}
    assert ("demo-mei", "mutual") in kinds
    assert any(k == "theirs" for _, k in kinds)
    assert all(i["card"]["user"]["id"] != "demo-you" for i in m["items"])
    b = client.get("/api/v1/wrapped/board?limit=5").json()
    assert b["total"] > 100 and len(b["items"]) == 5 and all(i["simulated"] for i in b["items"])
    tokyo = client.get("/api/v1/wrapped/board?q=tokyo").json()
    assert tokyo["total"] >= 1 and len(tokyo["items"]) <= tokyo["total"]


def test_wrapped_post_match_block_delete(client):
    a = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Wren", "zodiac": "gemini"}).json()["token"]
    b = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Ode", "city": "helsinki", "country": "finland", "age": 25}).json()["token"]
    assert client.put("/api/v1/wrapped/me", headers=H(a), json={"facts": {}, "clues": {"city": "x"}}).status_code == 422
    assert client.put("/api/v1/wrapped/me", json={"facts": {}, "clues": {"city": "a", "age": 20}}).status_code == 401
    ca = {"facts": {"city": "San Francisco", "age": 23, "zodiac": "gemini", "joined": "2019-04"},
          "clues": {"city": "helsinki", "age": 25, "joined": "2017"}, "note": "lmk"}
    cb = {"facts": {"city": "Helsinki", "age": 25, "joined": "2017-02"}, "clues": {"city": "SF", "age": 23, "zodiac": "Gemini"}}
    r = client.put("/api/v1/wrapped/me", headers=H(a), json=ca)
    assert r.status_code == 200 and r.json()["card"]["note"] == "lmk"
    assert client.put("/api/v1/wrapped/me", headers=H(b), json=cb).status_code == 200
    items = client.get("/api/v1/wrapped/matches", headers=H(a)).json()["items"]
    top = items[0]
    assert top["kind"] == "mutual" and not top["card"]["simulated"] and top["card"]["user"]["alias"] == "ode"
    assert set(top["forward"]["matched"]) >= {"city", "age", "joined"}
    b_id = top["card"]["user"]["id"]
    client.post("/api/v1/block", headers=H(a), json={"target_id": b_id})
    assert all(i["card"]["user"]["id"] != b_id for i in client.get("/api/v1/wrapped/matches", headers=H(a)).json()["items"])
    assert all(i["user"]["id"] != b_id for i in client.get("/api/v1/wrapped/board?q=helsinki&limit=60", headers=H(a)).json()["items"])
    assert client.delete("/api/v1/wrapped/me", headers=H(a)).status_code == 204
    assert client.get("/api/v1/wrapped/me", headers=H(a)).json()["card"] is None


# ---------------------------------------------------------------- spotify sign-in (fake Spotify)

def _fake_spotify(request):
    import httpx

    path = request.url.path
    if path == "/api/token":
        body = dict(x.split("=", 1) for x in request.content.decode().split("&"))
        assert body["grant_type"] == "authorization_code" and body["code_verifier"]
        return httpx.Response(200, json={"access_token": "fake-access"})
    assert request.headers["authorization"] == "Bearer fake-access"
    if path == "/v1/me":
        return httpx.Response(200, json={"id": "listener42", "display_name": "Real Name"})
    if path == "/v1/me/top/artists":
        return httpx.Response(200, json={"items": [{"name": "Slowdive"}, {"name": "wave to earth"}, {"name": "An Unknown Band"}]})
    if path == "/v1/me/top/tracks":
        return httpx.Response(200, json={"items": [{"name": "When the Sun Hits", "artists": [{"name": "Slowdive"}]}]})
    if path == "/v1/me/player/recently-played":
        return httpx.Response(200, json={"items": [
            {"played_at": "2026-12-01T02:10:00.000Z", "track": {"name": "seasons", "artists": [{"name": "wave to earth"}], "duration_ms": 245000}},
            {"played_at": "2026-12-01T02:15:00.000Z", "track": {"name": "Alison", "artists": [{"name": "Slowdive"}], "duration_ms": 230000}},
        ]})
    return httpx.Response(404)


@pytest.fixture
def spotify_on():
    import httpx

    from somewhere_api.services import spotify
    from somewhere_api.settings import settings

    object.__setattr__(settings, "spotify_client_id", "test-client")
    spotify.transport = httpx.MockTransport(_fake_spotify)
    yield spotify
    object.__setattr__(settings, "spotify_client_id", None)
    spotify.transport = None


def _state(url):
    from urllib.parse import parse_qs, urlparse

    q = parse_qs(urlparse(url).query)
    assert q["client_id"] == ["test-client"] and q["code_challenge_method"] == ["S256"] and "user-top-read" in q["scope"][0]
    return q["state"][0]


def test_spotify_off_by_default(client):
    assert client.get("/api/v1/spotify/status").json() == {"configured": False, "connected": False}
    assert client.post("/api/v1/spotify/start", json={"adult_confirmed": True}).status_code == 503


def test_spotify_sign_in_creates_private_profile(client, spotify_on):
    assert client.post("/api/v1/spotify/start", json={}).status_code == 403  # 18+ attestation first
    url = client.post("/api/v1/spotify/start", json={"adult_confirmed": True}).json()["url"]
    r = client.get("/api/v1/spotify/callback", params={"code": "c1", "state": _state(url)}, follow_redirects=False)
    assert r.status_code == 303 and "/connect/spotify?code=" in r.headers["location"]
    code = r.headers["location"].split("code=")[1]
    body = client.post("/api/v1/spotify/claim", json={"code": code}).json()
    assert body["new"] and body["user"]["profile"]["discoverable"] is False
    assert body["user"]["profile"]["alias"] == "listener"  # never the Spotify display name
    me = client.get("/api/v1/me", headers=H(body["token"])).json()
    assert {"slowdive", "wave to earth"} <= {a.lower() for a in me["preferences"]["artists"]}
    assert client.get("/api/v1/spotify/status", headers=H(body["token"])).json()["connected"]
    assert client.post("/api/v1/spotify/claim", json={"code": code}).status_code == 410  # one use only

    # signing in again finds the same account and doesn't duplicate plays
    url = client.post("/api/v1/spotify/start", json={"adult_confirmed": True}).json()["url"]
    r = client.get("/api/v1/spotify/callback", params={"code": "c2", "state": _state(url)}, follow_redirects=False)
    again = client.post("/api/v1/spotify/claim", json={"code": r.headers["location"].split("code=")[1]}).json()
    assert again["user"]["id"] == body["user"]["id"]
    assert client.get("/api/v1/me", headers=H(body["token"])).status_code == 401  # old device signed out
    imports_ = client.get("/api/v1/imports", headers=H(again["token"])).json()["items"]
    assert imports_[0]["stats"]["added"] == 0 and imports_[1]["stats"]["added"] == 2


def test_spotify_connect_existing_profile_and_bad_state(client, spotify_on):
    tok = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Mika"}).json()["token"]
    url = client.post("/api/v1/spotify/start", json={}, headers=H(tok)).json()["url"]  # members are already attested
    r = client.get("/api/v1/spotify/callback", params={"code": "c3", "state": _state(url)}, follow_redirects=False)
    # listener42 already belongs to the account from the previous test
    assert r.headers["location"].endswith("error=taken")
    r = client.get("/api/v1/spotify/callback", params={"code": "c4", "state": "made-up"}, follow_redirects=False)
    assert r.headers["location"].endswith("error=expired")
    r = client.get("/api/v1/spotify/callback", params={"error": "access_denied", "state": "x"}, follow_redirects=False)
    assert r.headers["location"].endswith("error=denied")


# ---------------------------------------------------------------- shareable profiles and nearby

def test_profile_pages_handles_and_visibility(client):
    a = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Rue"}).json()["token"]
    me = client.get("/api/v1/me", headers=H(a)).json()
    handle = me["profile"]["handle"]
    assert handle.startswith("rue-") and len(handle) == 8

    page = client.get(f"/api/v1/u/{handle}").json()  # anyone with the link
    assert page["user"]["alias"] == "rue" and page["top_artists"] and page["you"] is None
    assert page["twin"] and page["twin"]["user"]["handle"]

    b = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Ivo"}).json()["token"]
    seen = client.get(f"/api/v1/u/{handle}", headers=H(b)).json()
    assert 0 <= seen["you"]["similarity"] <= 1 and seen["you"]["sentences"]

    # handles: rename, taken, reserved, malformed
    assert client.patch("/api/v1/me", json={"handle": "rue.listens"}, headers=H(a)).json()["profile"]["handle"] == "rue.listens"
    assert client.get("/api/v1/u/rue.listens").status_code == 200 and client.get(f"/api/v1/u/{handle}").status_code == 404
    assert client.patch("/api/v1/me", json={"handle": "rue.listens"}, headers=H(b)).status_code == 409
    assert client.patch("/api/v1/me", json={"handle": "u0005"}, headers=H(b)).status_code == 409
    assert client.patch("/api/v1/me", json={"handle": "No Spaces!"}, headers=H(b)).status_code == 422

    # blocking hides the page; going private hides it from everyone but you
    a_id = client.get("/api/v1/me", headers=H(a)).json()["id"]
    client.post("/api/v1/block", json={"target_id": a_id}, headers=H(b))
    assert client.get("/api/v1/u/rue.listens", headers=H(b)).status_code == 404
    client.patch("/api/v1/me", json={"discoverable": False}, headers=H(a))
    assert client.get("/api/v1/u/rue.listens").status_code == 404
    assert client.get("/api/v1/u/rue.listens", headers=H(a)).json()["self"] is True

    # simulated listeners use their id as a handle
    other = next(n for n in client.get("/api/v1/network?limit=12").json()["nodes"] if not n["is_viewer"])
    assert client.get(f"/api/v1/u/{other['handle']}").json()["user"]["simulated"] is True


def test_nearby_scopes(client):
    tok = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Noor"}).json()["token"]
    city = client.get("/api/v1/nearby", params={"scope": "city"}, headers=H(tok)).json()
    assert city["city"] == "san francisco" and all(i["user"]["city"] == "san francisco" for i in city["items"])
    away = client.get("/api/v1/nearby", params={"scope": "elsewhere"}, headers=H(tok)).json()
    assert away["items"] and all(i["user"]["city"] != "san francisco" for i in away["items"])
    taste = client.get("/api/v1/nearby", params={"scope": "taste", "k": 5}, headers=H(tok)).json()
    assert len(taste["items"]) == 5 and all(i["user"]["handle"] for i in taste["items"])
    assert client.get("/api/v1/nearby", params={"scope": "nowhere"}).status_code == 422


def test_handle_edge_cases_and_university_visibility(client):
    tok = client.post("/api/v1/onboarding", json=ONBOARD | {"alias": "Demolition", "university": "usf"}).json()["token"]
    me = client.get("/api/v1/me", headers=H(tok)).json()
    handle = me["profile"]["handle"]
    assert handle.startswith("listener-")  # a reserved alias still gets a link
    assert client.get("/api/v1/me", headers=H(tok)).json()["profile"]["handle"] == handle  # stable across calls
    assert client.patch("/api/v1/me", json={"handle": None}, headers=H(tok)).status_code == 422

    # university defaults to "matches", so the public page hides it; the owner still sees it
    assert client.get(f"/api/v1/u/{handle}").json()["user"]["university"] is None
    assert client.get(f"/api/v1/u/{handle}", headers=H(tok)).json()["user"]["university"] == "usf"
    client.patch("/api/v1/me", json={"visibility": {"university": "public"}}, headers=H(tok))
    assert client.get(f"/api/v1/u/{handle}").json()["user"]["university"] == "usf"

    assert client.get("/api/v1/u/demo-you").status_code == 404  # the demo persona's page isn't public
