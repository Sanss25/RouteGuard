import { useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { plan } from "./api";
import type { Place, PlanRequest } from "./types";
import PlaceInput from "./components/PlaceInput";
import RouteList from "./components/RouteList";
import MapView, { levelLegend } from "./components/MapView";

const defaultDeparture = () => {
  const d = new Date(Date.now() + 3600_000); d.setMinutes(0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
};

export default function App() {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [dest, setDest] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState(35000);
  const [interval, setIntervalMi] = useState<10 | 25 | 50>(25);
  const [selected, setSelected] = useState("");
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);

  const m = useMutation({
    mutationFn: (r: PlanRequest) => plan(r),
    onSuccess: (d) => { setSelected(d.recommended_id ?? ""); setHour(0); },
  });

  const valid = !!origin && !!dest && load > 0 && load <= 120000 && !!departure;
  const heatTime = useMemo(() => {
    if (!departure) return "";
    return new Date(new Date(departure).getTime() + hour * 3600_000)
      .toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });
  }, [departure, hour]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!valid) return;
    m.mutate({ origin: origin!, destination: dest!, load_lb: load, interval_miles: interval,
      departure: new Date(departure).toISOString() });
  };

  return (
    <div className="app">
      <aside className="panel">
        <h1>Weather-Aware Truck Routing</h1>
        <form onSubmit={submit}>
          <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
          <PlaceInput label="Destination" value={dest} onChange={setDest} />
          <label className="field"><span>Departure</span>
            <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} />
          </label>
          <div className="two">
            <label className="field"><span>Load (lb)</span>
              <input type="number" min={1} max={120000} step={500} value={load} onChange={(e) => setLoad(Number(e.target.value))} />
            </label>
            <label className="field"><span>Checkpoint every</span>
              <select value={interval} onChange={(e) => setIntervalMi(Number(e.target.value) as 10 | 25 | 50)}>
                <option value={10}>10 mi</option><option value={25}>25 mi</option><option value={50}>50 mi</option>
              </select>
            </label>
          </div>
          <button className="primary" disabled={!valid || m.isPending}>{m.isPending ? "Analyzing routes…" : "Find safest route"}</button>
        </form>
        {m.isError && <div className="error" role="alert">{(m.error as Error).message}</div>}
        {m.data && <RouteList data={m.data} selected={selected} onSelect={setSelected} />}
      </aside>
      <main className="stage">
        <MapView data={m.data ?? null} selected={selected} hour={hour} showHeat={showHeat} />
        <div className="legend">
          {levelLegend.map((l) => <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>)}
        </div>
        {m.data && (
          <div className="slider">
            <label><input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Weather heatmap</label>
            <input type="range" min={0} max={m.data.heatmap.hours - 1} value={hour} onChange={(e) => setHour(Number(e.target.value))} disabled={!showHeat} />
            <b>+{hour}h</b> <span>{heatTime}</span>
          </div>
        )}
      </main>
    </div>
  );
}
