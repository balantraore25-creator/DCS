"""Connecteur asynchrone Sabre. Mode mock par défaut (SABRE_MOCK=true)."""
import itertools
import httpx
from dataclasses import dataclass
from typing import Optional
from app.config import settings

_seq = itertools.count(42)


@dataclass
class SabreResponse:
    success: bool
    seq_number: Optional[str] = None
    error_message: Optional[str] = None


async def sabre_checkin_call(flight_id: str, pax_id: str, seat: str, pax: dict | None = None) -> SabreResponse:
    if settings.sabre_mock:
        # Règle de démo : passeport expiré => rejet TIMATIC
        if pax and pax.get("passport_expiry") and pax["passport_expiry"] < "2027-01-01":
            return SabreResponse(False, error_message="TIMATIC: passeport expire dans moins de 6 mois")
        return SabreResponse(True, seq_number=f"{next(_seq):04d}")

    # NOTE: adapter au contrat réel (ACS_PassengerCheckInRQ / REST) de votre contrat Sabre.
    payload = {"flightId": flight_id, "paxId": pax_id, "seat": seat}
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.post(f"{settings.sabre_base_url}/v1/checkin",
                             json=payload, headers={"Authorization": f"Bearer {settings.sabre_token}"})
        if r.status_code != 200:
            return SabreResponse(False, error_message=f"Sabre HTTP {r.status_code}")
        d = r.json()
        return SabreResponse(True, seq_number=str(d.get("sequenceNumber", "0000")).zfill(4))
    except httpx.HTTPError as e:
        return SabreResponse(False, error_message=f"Sabre indisponible: {e}")
