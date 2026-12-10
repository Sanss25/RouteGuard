import type { PlanResponse, Route } from "../types";
import { LEVEL_COLORS, LEVEL_NAMES } from "../types";

const fmtDur = (s: number) => `${Math.floor(s / 3600)}h ${Math.round((s % 3600) / 60)}m`;
const fmtTime = (iso: string) => new Date(iso).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

function RiskBar({ r }: { r: Route }) {
  const s = r.summary;
  const parts = [s.low_miles, s.moderate_miles, s.high_miles, s.severe_miles, s.no_travel_miles];
  const total = r.distance_miles || 1;
  return (
    <div className="riskbar" role="img" aria-label="Miles by risk level">
      {parts.map((m, i) => m > 0 && <span key={i} title={`${LEVEL_NAMES[i]}: ${m} mi`} style={{ width: `${(m / total) * 100}%`, background: LEVEL_COLORS[i] }} />)}
      {s.unknown_miles > 0 && <span title={`Unknown: ${s.unknown_miles} mi`} style={{ width: `${(s.unknown_miles / total) * 100}%`, background: "#8a8f98" }} />}
    </div>
  );
}

export default function RouteList({ data, selected, onSelect }: { data: PlanResponse; selected: string; onSelect: (id: string) => void }) {
  const routes = [...data.routes].sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999));
  return (
    <div className="routes">
      {!data.recommended_id && <div className="warn">No route can be recommended because every route has incomplete weather coverage.</div>}
      {routes.map((r) => (
        <button key={r.id} className={`route ${selected === r.id ? "sel" : ""}`} onClick={() => onSelect(r.id)}>
          <div className="row">
            <strong>{r.via ? `via ${r.via}` : r.rank != null ? `Route ${r.rank}` : "Route · unranked"}</strong>
            {r.recommended && <em className="badge">Recommended</em>}
          </div>
          <div className="meta">{fmtDur(r.duration_s)} · {r.distance_miles} mi · arrive {fmtTime(r.arrival)}</div>
          <RiskBar r={r} />
          <div className="meta small">
            Worst: <b style={{ color: LEVEL_COLORS[r.summary.worst_level] }}>{LEVEL_NAMES[r.summary.worst_level]}</b>
            {" · "}Severe+ {(r.summary.severe_miles + r.summary.no_travel_miles).toFixed(0)} mi
            {" · "}High {r.summary.high_miles.toFixed(0)} mi · avg risk {r.summary.avg_risk.toFixed(2)}
          </div>
          {r.summary.unknown_miles > 0 && <div className="warn">No forecast for {r.summary.unknown_miles.toFixed(0)} mi</div>}
          {r.recommended && data.why.length > 0 && <div className="why">Why: {data.why.join("; ")}</div>}
        </button>
      ))}
      <details className="assump"><summary>Assumptions</summary><ul>{data.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></details>
    </div>
  );
}
