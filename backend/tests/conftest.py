"""Fixtures d'intégration : stack lancée via `docker compose up -d` (API sur :8000, Mongo sur :27017)."""
import os
import httpx
import pytest
from pymongo import MongoClient

from app.seed import build

API_URL = os.getenv("API_URL", "http://localhost:8000")
MONGO_URI = os.getenv("TEST_MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
MONGO_DB = os.getenv("MONGO_DB", "dcs")
FLIGHT = "AA123_20261211_JFK"


@pytest.fixture(scope="session")
def mongo():
    c = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        c.admin.command("ping")
    except Exception:
        pytest.skip("MongoDB injoignable : lancez `docker compose up -d`")
    yield c[MONGO_DB]
    c.close()


@pytest.fixture(scope="session")
def api_up():
    try:
        httpx.get(f"{API_URL}/health", timeout=3).raise_for_status()
    except Exception:
        pytest.skip("API injoignable sur " + API_URL)


@pytest.fixture(autouse=True)
def fresh_flight(mongo, api_up):
    """Réinitialise le vol de démo avant chaque test."""
    f = build()
    mongo.flights.replace_one({"_id": f["_id"]}, f, upsert=True)
    mongo.messages.delete_many({"flight_id": FLIGHT})
    yield


@pytest.fixture
def client():
    with httpx.Client(base_url=f"{API_URL}/api/v1", timeout=10) as c:
        yield c


@pytest.fixture
def checkin(client):
    def _do(pax_id: str, seat: str, flight: str = FLIGHT):
        return client.post(f"/flights/{flight}/checkin", json={"pax_id": pax_id, "requested_seat": seat})
    return _do
