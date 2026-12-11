"""BCBP (IATA Res. 792), PECTAB simplifié, BSM et LDM."""
from datetime import date


def _julian(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.timetuple().tm_yday:03d}"


def generate_bcbp(flight: dict, pax: dict, seat: str, seq: str) -> str:
    """BCBP mandatory items (format M, 1 segment)."""
    name = f"{pax['last_name']}/{pax['first_name']}"[:20].ljust(20)
    pnr = pax["pnr"][:6].ljust(7)
    carrier = flight["flight_number"][:2].ljust(3)
    fno = flight["flight_number"][2:].zfill(5)
    return (
        "M1" + name + "E" + pnr
        + flight["origin"] + flight["destination"] + carrier + fno
        + _julian(flight["departure_date"]) + pax.get("cabin", "Y")
        + seat.zfill(4) + seq.zfill(5) + "1" + "00"
    )


def generate_pectab(flight: dict, pax: dict, seat: str, seq: str) -> str:
    """Flux d'impression texte (à remplacer par le PECTAB réel de la compagnie)."""
    bcbp = generate_bcbp(flight, pax, seat, seq)
    lines = [
        "^XA",
        f"^FO40,40^A0N,40,40^FD{pax['last_name']}/{pax['first_name']}^FS",
        f"^FO40,100^A0N,30,30^FD{flight['flight_number']}  {flight['origin']}-{flight['destination']}  {flight['departure_date']}^FS",
        f"^FO40,150^A0N,60,60^FDSEAT {seat}^FS",
        f"^FO40,230^A0N,30,30^FDSEQ {seq}^FS",
        f"^FO40,280^BXN,6,200^FD{bcbp}^FS",
        "^XZ",
    ]
    return "\n".join(lines)


def build_bsm(flight: dict, pax: dict) -> str:
    """Baggage Source Message (IATA 740) simplifié, un message par bagage."""
    msgs = []
    for bag in pax.get("bags", []):
        msgs.append("\n".join([
            "BSM", ".V1/1" + flight["destination"],
            ".I/" + flight["flight_number"] + "/" + _julian(flight["departure_date"]) + flight["origin"],
            ".N/" + bag["tag_number"] + "001",
            ".P/" + f"{pax['last_name']}/{pax['first_name']}",
            f".W/K/{round(bag['weight_kg'])}/1", "ENDBSM",
        ]))
    return "\n".join(msgs)


def build_ldm(flight: dict) -> str:
    """Load Message simplifié : comptage passagers acceptés par cabine."""
    pax = [p for p in flight.get("passengers", []) if p.get("acceptance_status") == "CKIN"]
    by_cabin: dict[str, int] = {}
    for p in pax:
        by_cabin[p.get("cabin", "Y")] = by_cabin.get(p.get("cabin", "Y"), 0) + 1
    pax_str = "/".join(f"{c}{n}" for c, n in sorted(by_cabin.items())) or "0"
    bags = sum(len(p.get("bags", [])) for p in pax)
    return f"LDM\n{flight['flight_number']}/{_julian(flight['departure_date'])}.{flight['aircraft_type']}\n-{flight['destination']}.{pax_str}\nPAX/{len(pax)} BAG/{bags}\nENDLDM"


async def emit_bsm_event(db, flight_id: str, pax_id: str):
    flight = await db.flights.find_one({"_id": flight_id})
    if not flight:
        return
    pax = next((p for p in flight["passengers"] if p["pax_id"] == pax_id), None)
    if not pax:
        return
    await db.messages.insert_one({
        "flight_id": flight_id, "type": "BSM", "body": build_bsm(flight, pax)})
    await db.messages.insert_one({
        "flight_id": flight_id, "type": "LDM", "body": build_ldm(flight)})
