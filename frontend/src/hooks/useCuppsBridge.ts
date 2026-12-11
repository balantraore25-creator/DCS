import { useCallback, useEffect, useRef, useState } from "react";

export interface MrzData { last_name: string; first_name: string; passport_number: string; nationality: string; expiry: string }

/** Pont WebSocket local vers le démon CUPPS (scanner passeport + imprimante ATB). */
export function useCuppsBridge(onMrz: (d: MrzData) => void, url = "ws://localhost:9001/cupps") {
  const ws = useRef<WebSocket | null>(null);
  const cb = useRef(onMrz);
  cb.current = onMrz;
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let stop = false;
    let timer: number;
    const connect = () => {
      const s = new WebSocket(url);
      ws.current = s;
      s.onopen = () => setConnected(true);
      s.onclose = () => { setConnected(false); if (!stop) timer = window.setTimeout(connect, 3000); };
      s.onmessage = (e) => {
        try { const m = JSON.parse(e.data); if (m.type === "MRZ") cb.current(m.data as MrzData); } catch { /* ignore */ }
      };
    };
    connect();
    return () => { stop = true; clearTimeout(timer); ws.current?.close(); };
  }, [url]);

  const print = useCallback((pectab: string) => {
    if (ws.current?.readyState !== WebSocket.OPEN) return false;
    ws.current.send(JSON.stringify({ type: "PRINT_ATB", payload: pectab }));
    return true;
  }, []);

  return { connected, print };
}
