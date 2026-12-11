import { useEffect, useState } from "react";
import type { Seat } from "../services/api";

const COLORS: Record<string, string> = { AVAILABLE: "#e8f5e9", LOCKED: "#fff3cd", OCCUPIED: "#ffcdd2", BLOCKED: "#cfd8dc" };

interface Props { flightId: string; selected: string | null; onSelect: (seat: string) => void }

export default function SeatMapGrid({ flightId, selected, onSelect }: Props) {
  const [seats, setSeats] = useState<Record<string, Seat>>({});

  useEffect(() => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    let ws: WebSocket; let stop = false; let t: number;
    const connect = () => {
      ws = new WebSocket(`${proto}://${location.host}/ws/flights/${flightId}`);
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.seat_map) setSeats(m.seat_map); };
      ws.onclose = () => { if (!stop) t = window.setTimeout(connect, 2000); };
    };
    connect();
    return () => { stop = true; clearTimeout(t); ws?.close(); };
  }, [flightId]);

  const rows = [...new Set(Object.keys(seats).map((s) => parseInt(s)))].sort((a, b) => a - b);
  const cols = ["A", "B", "C", "D", "E", "F"];

  return (
    <div role="grid" aria-label="Plan de cabine" style={{ display: "inline-block" }}>
      {rows.map((r) => (
        <div key={r} style={{ display: "flex", gap: 4, marginBottom: 4, alignItems: "center" }}>
          <span style={{ width: 24, textAlign: "right", fontSize: 12 }}>{r}</span>
          {cols.map((c, i) => {
            const id = `${r}${c}`; const s = seats[id];
            if (!s) return <span key={c} style={{ width: 36 }} />;
            const clickable = s.status === "AVAILABLE";
            return (
              <span key={c} style={{ display: "flex" }}>
                {i === 3 && <span style={{ width: 16 }} />}
                <button
                  disabled={!clickable} onClick={() => onSelect(id)} title={`${id} – ${s.status}`}
                  style={{
                    width: 36, height: 36, borderRadius: 6, cursor: clickable ? "pointer" : "not-allowed",
                    background: COLORS[s.status], border: selected === id ? "2px solid #1565c0" : "1px solid #90a4ae",
                    fontWeight: s.exit_row ? 700 : 400,
                  }}>{c}</button>
              </span>
            );
          })}
        </div>
      ))}
      <Legend />
    </div>
  );
}

function Legend() {
  return (
    <div style={{ display: "flex", gap: 12, fontSize: 12, marginTop: 8 }}>
      {Object.entries(COLORS).map(([k, v]) => (
        <span key={k}><span style={{ display: "inline-block", width: 10, height: 10, background: v, border: "1px solid #90a4ae", marginRight: 4 }} />{k}</span>
      ))}
    </div>
  );
}
