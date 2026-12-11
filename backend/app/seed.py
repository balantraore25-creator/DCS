"""Données de démo : python -m app.seed"""
import asyncio
from app.db import db


def build():
    seats = {}
    for row in range(10, 16):
        for col in "ABCDEF":
            seats[f"{row}{col}"] = {"zone": "0B", "status": "AVAILABLE", "pax_id": None, "exit_row": row == 12}
    return {
        "_id": "AA123_20261211_JFK", "flight_number": "AA123", "departure_date": "2026-12-11",
        "origin": "DFW", "destination": "JFK", "aircraft_type": "B738", "status": "OPEN",
        "seat_map": seats,
        "passengers": [
            {"pax_id": "PAX_9812", "pnr": "XYZ789", "last_name": "DUPONT", "first_name": "JEAN",
             "eticket": "0012345678901", "cabin": "Y", "seat": None, "acceptance_status": "BOOKED",
             "seq_number": None, "apis_verified": False,
             "bags": [{"tag_number": "0001458921", "weight_kg": 18.5, "status": "TAGGED"}]},
            {"pax_id": "PAX_9813", "pnr": "ABC123", "last_name": "MARTIN", "first_name": "LEA",
             "eticket": "0012345678902", "cabin": "Y", "seat": None, "acceptance_status": "BOOKED",
             "seq_number": None, "apis_verified": False, "bags": []},
        ],
    }


async def main():
    f = build()
    await db.flights.replace_one({"_id": f["_id"]}, f, upsert=True)
    print("Seed OK:", f["_id"])


if __name__ == "__main__":
    asyncio.run(main())
