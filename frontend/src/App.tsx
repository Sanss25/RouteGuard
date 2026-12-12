import { useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { plan } from "./api";
import type { Place, PlanRequest } from "./types";
import PlaceInput from "./components/PlaceInput";
import RouteList from "./components/RouteList";
import MapView, { levelLegend } from "./components/MapView";

const defaultDeparture = () => {
  const d = new Date(Date.now() + 3600_000);
  d.setMinutes(0, 0, 0);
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
    onSuccess: (d) => {
      setSelected(d.recommended_id ?? "");
      setHour(0);
    },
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
    m.mutate({
      origin: origin!,
      destination: dest!,
      load_lb: load,
      interval_miles: interval,
      departure: new Date(departure).toISOString(),
    });
  };

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/" aria-label="RouteGuard home">
          <span className="brand-mark">R</span>
          <span className="brand-copy">
            <strong>ROUTEGUARD</strong>
            <small>WEATHER INTELLIGENCE</small>
          </span>
        </a>
        <div className="topbar-center">
          <span className="topbar-pulse" />
          ROUTE INTELLIGENCE SYSTEM
        </div>
        <div className="topbar-right">
          <span className="system-status"><i /> SYSTEM OPERATIONAL</span>
          <span className="version-label">LIVE PLANNER</span>
        </div>
      </header>

      <div className="dashboard">
        <aside className="panel">
          <div className="panel-intro">
            <div className="eyebrow">MISSION CONTROL <span>01 / PLAN</span></div>
            <h1>Plan a safer<br /><em>journey.</em></h1>
            <p>Compare routes with live weather intelligence and risk-aware recommendations.</p>
          </div>

          <form className="planner-form" onSubmit={submit}>
            <div className="section-label"><span className="section-number">01</span> ROUTE DETAILS</div>
            <div className="location-stack">
              <div className="location-rail"><span className="origin-dot" /><i /><span className="destination-dot" /></div>
              <div className="location-fields">
                <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
                <PlaceInput label="Destination" value={dest} onChange={setDest} />
              </div>
            </div>

            <div className="section-label config-label"><span className="section-number">02</span> JOURNEY PARAMETERS</div>
            <label className="field">
              <span>Departure date & time</span>
              <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} />
            </label>
            <div className="two">
              <label className="field">
                <span>Cargo load <small>POUNDS</small></span>
                <input type="number" min={1} max={120000} step={500} value={load} onChange={(e) => setLoad(Number(e.target.value))} />
              </label>
              <label className="field">
                <span>Checkpoint interval</span>
                <select value={interval} onChange={(e) => setIntervalMi(Number(e.target.value) as 10 | 25 | 50)}>
                  <option value={10}>Every 10 mi</option>
                  <option value={25}>Every 25 mi</option>
                  <option value={50}>Every 50 mi</option>
                </select>
              </label>
            </div>
            <button className="primary" disabled={!valid || m.isPending}>
              <span>{m.isPending ? "ANALYZING ROUTES..." : "ANALYZE ROUTES"}</span>
              <b aria-hidden="true">↗</b>
            </button>
            <div className="form-footnote"><span>✳</span> Weather conditions are evaluated at estimated checkpoint arrival times.</div>
          </form>

          {m.isError && <div className="error" role="alert">{(m.error as Error).message}</div>}

          {m.data ? (
            <div className="results-panel">
              <div className="section-label results-heading"><span className="section-number">03</span> ROUTE OPTIONS <span className="results-count">{m.data.routes.length} FOUND</span></div>
              <RouteList data={m.data} selected={selected} onSelect={setSelected} />
            </div>
          ) : (
            <div className="sidebar-note">
              <span className="note-icon">✳</span>
              <div><strong>WEATHER-AWARE BY DESIGN</strong><p>RouteGuard evaluates wind, rain and snow along your journey before recommending a route.</p></div>
            </div>
          )}

          <div className="sidebar-footer"><span>ROUTEGUARD</span><span>BUILT FOR BETTER DECISIONS</span></div>
        </aside>

        <main className="stage">
          <div className="map-topline">
            <div><span className="eyebrow">LIVE OPERATIONS MAP</span><strong>{m.data ? "Route analysis" : "Your route workspace"}</strong></div>
            <div className="map-topline-right"><span className="map-live-dot" /> WEATHER LAYER <b>{showHeat ? "ON" : "OFF"}</b></div>
          </div>

          <MapView data={m.data ?? null} selected={selected} hour={hour} showHeat={showHeat} />

          {!m.data && (
            <div className="map-empty-hint">
              <span className="empty-crosshair">⌖</span>
              <strong>YOUR JOURNEY, WITH MORE CONTEXT.</strong>
              <p>Enter your route details to visualize alternatives, forecast conditions and risk across the corridor.</p>
            </div>
          )}

          <div className="legend">
            <div className="legend-title">WEATHER RISK</div>
            {levelLegend.map((l) => <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>)}
          </div>

          {m.data && (
            <div className="slider">
              <div className="forecast-heading">
                <div><span className="eyebrow">FORECAST TIMELINE</span><strong>Weather outlook</strong></div>
                <div className="forecast-time"><b>+{hour}H</b><span>{heatTime}</span></div>
              </div>
              <div className="forecast-controls">
                <button
  type="button"
  className="heat-toggle"
  onClick={() => setShowHeat((prev) => !prev)}
  aria-pressed={showHeat}
>
  <span className="toggle-ui" />
  Heatmap
</button>
                <input type="range" min={0} max={m.data.heatmap.hours - 1} value={hour} onChange={(e) => setHour(Number(e.target.value))} disabled={!showHeat} />
                <span className="range-end">48H</span>
              </div>
              <div className="timeline-labels"><span>NOW</span><span>+12H</span><span>+24H</span><span>+36H</span><span>+48H</span></div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
