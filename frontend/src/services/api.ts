export interface Seat { zone: string; status: "AVAILABLE" | "LOCKED" | "OCCUPIED" | "BLOCKED"; pax_id: string | null; exit_row: boolean }
export interface Passenger {
  pax_id: string; pnr: string; last_name: string; first_name: string; eticket: string;
  cabin: string; seat: string | null; acceptance_status: string; seq_number: string | null;
}
export interface CheckinResult { status: string; seat: string; seq_number: string; pectab: string }

const BASE = "/api/v1";

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(e.detail ?? `Erreur HTTP ${r.status}`);
  }
  return r.json();
}

export const api = {
  passengers: (flightId: string, q = "") =>
    fetch(`${BASE}/flights/${flightId}/passengers?q=${encodeURIComponent(q)}`).then(j<Passenger[]>),
  checkin: (flightId: string, pax_id: string, requested_seat: string) =>
    fetch(`${BASE}/flights/${flightId}/checkin`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pax_id, requested_seat }),
    }).then(j<CheckinResult>),
  cancel: (flightId: string, pax_id: string) =>
    fetch(`${BASE}/flights/${flightId}/cancel?pax_id=${pax_id}`, { method: "POST" }).then(j<{ status: string }>),
};
