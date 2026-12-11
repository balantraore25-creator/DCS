from app.core.iata_parser import generate_bcbp, build_ldm

F = {"flight_number": "AA123", "departure_date": "2026-12-11", "origin": "DFW",
     "destination": "JFK", "aircraft_type": "B738", "passengers": []}
P = {"last_name": "DUPONT", "first_name": "JEAN", "pnr": "XYZ789", "cabin": "Y"}


def test_bcbp_starts_with_format_and_name():
    s = generate_bcbp(F, P, "12B", "0042")
    assert s.startswith("M1DUPONT/JEAN")
    assert "DFWJFK" in s and "00123" not in s[:5]


def test_ldm_counts_checked_in():
    f = {**F, "passengers": [{"acceptance_status": "CKIN", "cabin": "Y", "bags": []}]}
    assert "PAX/1" in build_ldm(f)
