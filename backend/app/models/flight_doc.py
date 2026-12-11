from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class Bag(BaseModel):
    tag_number: str
    weight_kg: float
    status: Literal["TAGGED", "LOADED", "OFFLOADED"] = "TAGGED"


class Passenger(BaseModel):
    pax_id: str
    pnr: str
    last_name: str
    first_name: str
    eticket: str
    cabin: str = "Y"
    seat: Optional[str] = None
    acceptance_status: Literal["BOOKED", "CKIN", "BOARDED", "CANCELLED"] = "BOOKED"
    seq_number: Optional[str] = None
    apis_verified: bool = False
    nationality: Optional[str] = None
    passport_number: Optional[str] = None
    passport_expiry: Optional[str] = None
    bags: List[Bag] = Field(default_factory=list)


class Seat(BaseModel):
    zone: str = "0B"
    status: Literal["AVAILABLE", "LOCKED", "OCCUPIED", "BLOCKED"] = "AVAILABLE"
    pax_id: Optional[str] = None
    exit_row: bool = False


class FlightDoc(BaseModel):
    id: str = Field(alias="_id")
    flight_number: str
    departure_date: str
    origin: str
    destination: str
    aircraft_type: str = "B738"
    status: Literal["OPEN", "CLOSED", "DEPARTED"] = "OPEN"
    seat_map: Dict[str, Seat] = Field(default_factory=dict)
    passengers: List[Passenger] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class CheckinRequest(BaseModel):
    pax_id: str
    requested_seat: str


class CheckinResponse(BaseModel):
    status: str
    seat: str
    seq_number: str
    pectab: str
