from fastapi import APIRouter, BackgroundTasks, HTTPException
from app.db import db
from app.config import settings
from app.core.sabre_client import sabre_checkin_call
from app.core.iata_parser import generate_pectab, emit_bsm_event
from app.models.flight_doc import CheckinRequest, CheckinResponse
from app.services import seat_lock

router = APIRouter()


@router.get("/flights/{flight_id}")
async def get_flight(flight_id: str):
    f = await db.flights.find_one({"_id": flight_id})
    if not f:
        raise HTTPException(404, "Vol introuvable")
    return f


@router.get("/flights/{flight_id}/passengers")
async def search_passengers(flight_id: str, q: str = ""):
    f = await db.flights.find_one({"_id": flight_id}, {"passengers": 1})
    if not f:
        raise HTTPException(404, "Vol introuvable")
    q = q.upper()
    return [p for p in f["passengers"]
            if not q or q in p["last_name"].upper() or q == p["pnr"] or q == p["eticket"]]


@router.post("/flights/{flight_id}/checkin", response_model=CheckinResponse)
async def accept_passenger(flight_id: str, body: CheckinRequest, background_tasks: BackgroundTasks):
    try:
        seat = seat_lock.validate_seat(body.requested_seat)
    except ValueError as e:
        raise HTTPException(422, str(e))

    # 1. Verrou atomique
    flight = await seat_lock.lock_seat(db, flight_id, body.pax_id, seat, settings.lock_ttl_seconds)
    if not flight:
        raise HTTPException(409, "Siège déjà occupé, vol fermé, ou passager introuvable")
    pax = next(p for p in flight["passengers"] if p["pax_id"] == body.pax_id)

    # 2. Hôte central
    resp = await sabre_checkin_call(flight_id, body.pax_id, seat, pax)
    if not resp.success:
        await seat_lock.release_seat(db, flight_id, body.pax_id, seat)  # 3. rollback
        raise HTTPException(400, resp.error_message)

    # 3. Confirmation + libération de l'ancien siège éventuel
    await seat_lock.free_previous_seat(db, flight_id, body.pax_id, seat)
    await seat_lock.confirm_seat(db, flight_id, body.pax_id, seat, resp.seq_number)

    # 4. Messages IATA asynchrones
    background_tasks.add_task(emit_bsm_event, db, flight_id, body.pax_id)

    # 5. Flux d'impression
    pectab = generate_pectab(flight, pax, seat, resp.seq_number)
    return CheckinResponse(status="CHECKED_IN", seat=seat, seq_number=resp.seq_number, pectab=pectab)


@router.post("/flights/{flight_id}/cancel")
async def cancel_checkin(flight_id: str, pax_id: str):
    f = await db.flights.find_one({"_id": flight_id, "passengers.pax_id": pax_id}, {"passengers.$": 1})
    if not f:
        raise HTTPException(404, "Passager introuvable")
    seat = f["passengers"][0].get("seat")
    if seat:
        await seat_lock.release_seat(db, flight_id, pax_id, seat)
    await db.flights.update_one(
        {"_id": flight_id, "passengers.pax_id": pax_id},
        {"$set": {"passengers.$.acceptance_status": "BOOKED", "passengers.$.seat": None,
                  "passengers.$.seq_number": None}})
    return {"status": "CANCELLED"}
