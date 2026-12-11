"""Attribution atomique de siège (MongoDB find_one_and_update)."""
import re
from datetime import datetime, timedelta, timezone
from pymongo import ReturnDocument

SEAT_RE = re.compile(r"^\d{1,2}[A-K]$")


def validate_seat(seat: str) -> str:
    seat = seat.upper()
    if not SEAT_RE.match(seat):
        raise ValueError(f"Siège invalide: {seat}")
    return seat


async def lock_seat(db, flight_id: str, pax_id: str, seat: str, ttl: int = 60):
    """Pose un verrou LOCKED si le siège est AVAILABLE et le pax inscrit sur le vol.
    Renvoie le document (après update) ou None."""
    seat = validate_seat(seat)
    expires = datetime.now(timezone.utc) + timedelta(seconds=ttl)
    return await db.flights.find_one_and_update(
        {
            "_id": flight_id,
            "status": "OPEN",
            f"seat_map.{seat}.status": "AVAILABLE",
            "passengers": {"$elemMatch": {"pax_id": pax_id, "acceptance_status": {"$in": ["BOOKED", "CKIN"]}}},
        },
        {"$set": {
            f"seat_map.{seat}.status": "LOCKED",
            f"seat_map.{seat}.pax_id": pax_id,
            f"seat_map.{seat}.lock_expires": expires,
        }},
        return_document=ReturnDocument.AFTER,
    )


async def release_seat(db, flight_id: str, pax_id: str, seat: str):
    """Libère le siège seulement s'il est détenu par ce pax (jamais celui d'un autre)."""
    seat = validate_seat(seat)
    await db.flights.update_one(
        {"_id": flight_id, f"seat_map.{seat}.pax_id": pax_id},
        {"$set": {f"seat_map.{seat}.status": "AVAILABLE", f"seat_map.{seat}.pax_id": None},
         "$unset": {f"seat_map.{seat}.lock_expires": ""}},
    )


async def confirm_seat(db, flight_id: str, pax_id: str, seat: str, seq_number: str):
    seat = validate_seat(seat)
    return await db.flights.update_one(
        {"_id": flight_id, f"seat_map.{seat}.pax_id": pax_id, "passengers.pax_id": pax_id},
        {"$set": {
            f"seat_map.{seat}.status": "OCCUPIED",
            "passengers.$.seat": seat,
            "passengers.$.acceptance_status": "CKIN",
            "passengers.$.seq_number": seq_number,
            "passengers.$.apis_verified": True,
        }, "$unset": {f"seat_map.{seat}.lock_expires": ""}},
    )


async def free_previous_seat(db, flight_id: str, pax_id: str, new_seat: str):
    """Changement de siège : libère l'ancien siège du pax."""
    doc = await db.flights.find_one({"_id": flight_id, "passengers.pax_id": pax_id}, {"passengers.$": 1})
    if doc and doc["passengers"][0].get("seat") and doc["passengers"][0]["seat"] != new_seat:
        await release_seat(db, flight_id, pax_id, doc["passengers"][0]["seat"])


async def purge_expired_locks(db):
    now = datetime.now(timezone.utc)
    async for f in db.flights.find({"status": "OPEN"}, {"seat_map": 1}):
        for s, v in f.get("seat_map", {}).items():
            if v.get("status") == "LOCKED" and v.get("lock_expires") and v["lock_expires"].replace(tzinfo=timezone.utc) < now:
                await release_seat(db, f["_id"], v["pax_id"], s)
