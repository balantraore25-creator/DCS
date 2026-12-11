import { useState } from "react";
import PaxForm from "./components/PaxForm";
import SeatMapGrid from "./components/SeatMapGrid";
import { useCuppsBridge, type MrzData } from "./hooks/useCuppsBridge";
import { api, type Passenger } from "./services/api";

const FLIGHT_ID = "AA123_20261211_JFK";

export default function App() {
  const [mrz, setMrz] = useState<MrzData | null>(null);
  const [pax, setPax] = useState<Passenger | null>(null);
  const [seat, setSeat] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const { connected, print } = useCuppsBridge(setMrz);

  const accept = async () => {
    if (!pax || !seat) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api.checkin(FLIGHT_ID, pax.pax_id, seat);
      const printed = print(r.pectab);
      setMsg({ ok: true, text: `Accepté – siège ${r.seat}, séquence ${r.seq_number}. ${printed ? "Carte envoyée à l'imprimante." : "Imprimante CUPPS non connectée."}` });
      setPax(null); setSeat(null);
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    } finally { setBusy(false); }
  };

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1000, margin: "24px auto", padding: "0 16px" }}>
      <h1>Acceptation – AA123 DFW→JFK</h1>
      <p style={{ fontSize: 13 }}>Pont CUPPS : {connected ? "🟢 connecté" : "🔴 déconnecté"}</p>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32 }}>
        <section>
          <h2>Passager</h2>
          <PaxForm flightId={FLIGHT_ID} mrz={mrz} onSelect={setPax} />
          {pax && <p>Sélectionné : <b>{pax.last_name}/{pax.first_name}</b></p>}
        </section>
        <section>
          <h2>Plan de cabine</h2>
          <SeatMapGrid flightId={FLIGHT_ID} selected={seat} onSelect={setSeat} />
          <p>Siège choisi : <b>{seat ?? "—"}</b></p>
        </section>
      </div>
      <button onClick={accept} disabled={!pax || !seat || busy} style={{ marginTop: 16, padding: "10px 24px", fontSize: 16 }}>
        {busy ? "Traitement…" : "Accepter le passager"}
      </button>
      {msg && <p role="status" style={{ color: msg.ok ? "#2e7d32" : "#c62828" }}>{msg.text}</p>}
    </div>
  );
}
