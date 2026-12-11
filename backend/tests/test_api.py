import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.conftest import FLIGHT

pytestmark = pytest.mark.integration


def seat_status(mongo, seat):
    return mongo.flights.find_one({"_id": FLIGHT})["seat_map"][seat]["status"]


def pax_doc(mongo, pax_id):
    f = mongo.flights.find_one({"_id": FLIGHT})
    return next(p for p in f["passengers"] if p["pax_id"] == pax_id)


# ---------- lecture ----------
def test_get_flight(client):
    r = client.get(f"/flights/{FLIGHT}")
    assert r.status_code == 200
    assert r.json()["flight_number"] == "AA123"


def test_get_unknown_flight_404(client):
    assert client.get("/flights/NOPE").status_code == 404


def test_search_passenger_by_name_and_pnr(client):
    r = client.get(f"/flights/{FLIGHT}/passengers", params={"q": "dupont"})
    assert [p["pax_id"] for p in r.json()] == ["PAX_9812"]
    r = client.get(f"/flights/{FLIGHT}/passengers", params={"q": "ABC123"})
    assert [p["pax_id"] for p in r.json()] == ["PAX_9813"]


# ---------- check-in nominal ----------
def test_checkin_nominal(client, checkin, mongo):
    r = checkin("PAX_9812", "12B")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "CHECKED_IN" and body["seat"] == "12B"
    assert len(body["seq_number"]) == 4
    assert "^XA" in body["pectab"] and "DUPONT/JEAN" in body["pectab"]

    assert seat_status(mongo, "12B") == "OCCUPIED"
    p = pax_doc(mongo, "PAX_9812")
    assert p["acceptance_status"] == "CKIN" and p["seat"] == "12B" and p["apis_verified"] is True


def test_checkin_lowercase_seat_is_normalised(checkin):
    assert checkin("PAX_9812", "12b").json()["seat"] == "12B"


# ---------- erreurs ----------
def test_seat_conflict_409(checkin):
    assert checkin("PAX_9812", "12B").status_code == 200
    assert checkin("PAX_9813", "12B").status_code == 409


def test_invalid_seat_422(checkin, mongo):
    assert checkin("PAX_9813", "ZZ").status_code == 422
    assert pax_doc(mongo, "PAX_9813")["acceptance_status"] == "BOOKED"


def test_unknown_seat_or_pax_409(checkin):
    assert checkin("PAX_9813", "99A").status_code == 409
    assert checkin("PAX_UNKNOWN", "11A").status_code == 409


def test_closed_flight_rejected(checkin, mongo):
    mongo.flights.update_one({"_id": FLIGHT}, {"$set": {"status": "CLOSED"}})
    assert checkin("PAX_9812", "11A").status_code == 409


# ---------- rollback Sabre / TIMATIC ----------
def test_sabre_rejection_rolls_back_lock(checkin, mongo):
    mongo.flights.update_one(
        {"_id": FLIGHT, "passengers.pax_id": "PAX_9813"},
        {"$set": {"passengers.$.passport_expiry": "2026-12-31"}},
    )
    r = checkin("PAX_9813", "11A")
    assert r.status_code == 400
    assert "TIMATIC" in r.json()["detail"]
    assert seat_status(mongo, "11A") == "AVAILABLE"
    assert mongo.flights.find_one({"_id": FLIGHT})["seat_map"]["11A"]["pax_id"] is None
    assert pax_doc(mongo, "PAX_9813")["acceptance_status"] == "BOOKED"
    # le siège reste utilisable par un autre passager
    assert checkin("PAX_9812", "11A").status_code == 200


# ---------- changement de siège / annulation ----------
def test_change_seat_frees_previous(checkin, mongo):
    assert checkin("PAX_9812", "12B").status_code == 200
    assert checkin("PAX_9812", "14C").status_code == 200
    assert seat_status(mongo, "12B") == "AVAILABLE"
    assert seat_status(mongo, "14C") == "OCCUPIED"
    assert pax_doc(mongo, "PAX_9812")["seat"] == "14C"


def test_cancel_frees_seat(client, checkin, mongo):
    checkin("PAX_9812", "12B")
    r = client.post(f"/flights/{FLIGHT}/cancel", params={"pax_id": "PAX_9812"})
    assert r.status_code == 200
    assert seat_status(mongo, "12B") == "AVAILABLE"
    p = pax_doc(mongo, "PAX_9812")
    assert p["acceptance_status"] == "BOOKED" and p["seat"] is None


def test_cancel_unknown_pax_404(client):
    assert client.post(f"/flights/{FLIGHT}/cancel", params={"pax_id": "NOPE"}).status_code == 404


# ---------- concurrence ----------
def test_concurrent_same_seat_only_one_wins(checkin, mongo):
    def go(pax):
        return checkin(pax, "15F").status_code

    for _ in range(3):  # répété pour augmenter la chance de collision
        with ThreadPoolExecutor(max_workers=2) as ex:
            codes = sorted(ex.map(go, ["PAX_9812", "PAX_9813"]))
        assert codes == [200, 409]
        # remise à zéro entre deux tours
        mongo.flights.update_one({"_id": FLIGHT}, {"$set": {
            "seat_map.15F.status": "AVAILABLE", "seat_map.15F.pax_id": None,
            "passengers.0.acceptance_status": "BOOKED", "passengers.1.acceptance_status": "BOOKED"}})


# ---------- messages IATA ----------
def test_bsm_and_ldm_emitted(checkin, mongo):
    checkin("PAX_9812", "12B")
    msgs = []
    for _ in range(30):  # BackgroundTasks : on attend jusqu'à 3 s
        msgs = list(mongo.messages.find({"flight_id": FLIGHT}))
        if len(msgs) >= 2:
            break
        time.sleep(0.1)
    by_type = {m["type"]: m["body"] for m in msgs}
    assert "0001458921" in by_type["BSM"]
    assert "PAX/1" in by_type["LDM"] and "BAG/1" in by_type["LDM"]


# ---------- WebSocket (Change Stream) ----------
def test_websocket_snapshot_then_update(checkin):
    import json
    from websockets.sync.client import connect
    from tests.conftest import API_URL

    url = API_URL.replace("http", "ws") + f"/ws/flights/{FLIGHT}"
    with connect(url, open_timeout=5) as ws:
        first = json.loads(ws.recv(timeout=5))
        assert first["type"] == "snapshot" and first["seat_map"]["12B"]["status"] == "AVAILABLE"

        checkin("PAX_9812", "12B")
        seen = set()
        deadline = time.time() + 5
        while time.time() < deadline and "OCCUPIED" not in seen:
            m = json.loads(ws.recv(timeout=5))
            seen.add(m["seat_map"]["12B"]["status"])
        assert "OCCUPIED" in seen
