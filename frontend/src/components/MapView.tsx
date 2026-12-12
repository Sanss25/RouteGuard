import { useEffect, useRef } from "react";
import maplibregl, { Map as MLMap, GeoJSONSource } from "maplibre-gl";
import type { PlanResponse } from "../types";
import { LEVEL_COLORS, LEVEL_NAMES, UNKNOWN_COLOR } from "../types";

type Props = { data: PlanResponse | null; selected: string; hour: number; showHeat: boolean };
const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;
const levelColor: maplibregl.ExpressionSpecification = [
  "match", ["get", "level"], 0, LEVEL_COLORS[0], 1, LEVEL_COLORS[1], 2, LEVEL_COLORS[2],
  3, LEVEL_COLORS[3], 4, LEVEL_COLORS[4], UNKNOWN_COLOR];

export default function MapView({ data, selected, hour, showHeat }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<MLMap | null>(null);
  const ready = useRef(false);
  const latest = useRef({ data, selected, hour, showHeat });
  latest.current = { data, selected, hour, showHeat };

  // ---- init once
  useEffect(() => {
    const m = new maplibregl.Map({
      container: el.current!, center: [-98, 39], zoom: 3.5,
      style: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
    });
    map.current = m;
    const resizeObserver = new ResizeObserver(() => {
      m.resize();
    });

resizeObserver.observe(el.current!);
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => {
      m.addSource("heat", { type: "geojson", data: EMPTY });
      m.addSource("routes", { type: "geojson", data: EMPTY });
      m.addSource("cps", { type: "geojson", data: EMPTY });
      m.addLayer({
        id: "heat", type: "heatmap", source: "heat",
        paint: {
          "heatmap-weight": ["get", "h0"],
          "heatmap-intensity": 1,
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 28, 6, 60, 9, 110],
          "heatmap-opacity": 0.65,
          "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(46,158,91,0)", 0.15, "rgba(46,158,91,0.7)", 0.35, "rgba(228,192,0,0.8)",
            0.6, "rgba(240,138,36,0.85)", 0.8, "rgba(217,48,37,0.9)", 1, "rgba(106,27,154,0.95)"],
        },
      });
      m.addLayer({ id: "route-casing", type: "line", source: "routes",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#fff", "line-width": 8 } });
      m.addLayer({ id: "route-line", type: "line", source: "routes",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#9aa0a6", "line-width": 4 } });
      m.addLayer({ id: "cps", type: "circle", source: "cps",
        paint: { "circle-color": levelColor, "circle-stroke-color": "#fff", "circle-stroke-width": 1.5,
                 "circle-radius": 5, "circle-opacity": 0.35 } });
      m.on("click", "cps", (e) => {
        const f = e.features?.[0]; if (!f) return;
        const p = f.properties as Record<string, string>;
        const html = `<div class="pop"><b>${p.levelName}</b> · mile ${p.mile}<br/>ETA ${new Date(p.eta).toLocaleString()}<br/>` +
          (p.wind !== "" ? `Wind ${p.wind} mph · Rain ${p.rain} in/hr · Snow ${p.snow} in/hr` : "No forecast data") +
          (p.reasons ? `<br/><i>${p.reasons}</i>` : "") + `</div>`;
        new maplibregl.Popup({
  offset: 8,
  className: "routeguard-popup",
})
  .setLngLat(e.lngLat)
  .setHTML(html)
  .addTo(m);
      });
      m.on("mouseenter", "cps", () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", "cps", () => (m.getCanvas().style.cursor = ""));
      ready.current = true;
      applyData(); applySelection(); applyHeat();
    });
    return () => {
      resizeObserver.disconnect();
      m.remove();
      map.current = null;
      ready.current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function applyData() {
    const m = map.current; const { data } = latest.current;
    if (!m || !ready.current) return;
    if (!data) {
      (m.getSource("routes") as GeoJSONSource).setData(EMPTY);
      (m.getSource("cps") as GeoJSONSource).setData(EMPTY);
      (m.getSource("heat") as GeoJSONSource).setData(EMPTY);
      return;
    }
    (m.getSource("routes") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: data.routes.map((r) => ({ type: "Feature", properties: { id: r.id },
        geometry: { type: "LineString", coordinates: r.coords } })),
    });
    (m.getSource("cps") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: data.routes.flatMap((r) => r.checkpoints.map((c) => ({
        type: "Feature" as const,
        properties: { routeId: r.id, level: c.level ?? -1, levelName: c.level_name, mile: c.mile, eta: c.eta,
          wind: c.weather?.wind_mph ?? "", rain: c.weather?.rain_in_hr ?? "", snow: c.weather?.snow_in_hr ?? "",
          reasons: c.reasons.join("; ") },
        geometry: { type: "Point" as const, coordinates: [c.lon, c.lat] },
      }))),
    });
    // all 49 hours baked into properties h0..h48 -> slider only changes a paint expression
    (m.getSource("heat") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: data.heatmap.points.map((p) => ({
        type: "Feature" as const,
        properties: Object.fromEntries(p.levels.map((l, i) => [`h${i}`, l == null ? 0 : (l + 0.4) / 4.4])),
        geometry: { type: "Point" as const, coordinates: [p.lon, p.lat] },
      })),
    });
    const b = new maplibregl.LngLatBounds();
    data.routes.forEach((r) => r.coords.forEach((c) => b.extend(c as [number, number])));
    m.fitBounds(b, { padding: 60, duration: 600 });
  }

  function applySelection() {
    const m = map.current; if (!m || !ready.current) return;
    const sel = latest.current.selected;
    const isSel: maplibregl.ExpressionSpecification = ["==", ["get", "id"], sel];
    m.setPaintProperty("route-line", "line-color", ["case", isSel, "#1a56db", "#9aa0a6"]);
    m.setPaintProperty("route-line", "line-width", ["case", isSel, 6, 4]);
    m.setPaintProperty("route-casing", "line-width", ["case", isSel, 9, 6]);
    m.setPaintProperty("cps", "circle-radius", ["case", ["==", ["get", "routeId"], sel], 7, 4]);
    m.setPaintProperty("cps", "circle-opacity", ["case", ["==", ["get", "routeId"], sel], 1, 0.35]);
    // draw the selected route on top of the others
    m.setLayoutProperty("route-line", "line-sort-key", ["case", isSel, 1, 0]);
  }

  function applyHeat() {
  const m = map.current;
  if (!m || !ready.current) return;

  const { hour, showHeat } = latest.current;

  m.setLayoutProperty("heat", "visibility", showHeat ? "visible" : "none");

  m.setPaintProperty(
    "heat",
    "heatmap-opacity",
    showHeat ? 0.65 : 0
  );

  m.setPaintProperty("heat", "heatmap-weight", ["get", `h${hour}`]);
}

  useEffect(applyData, [data]);
  useEffect(applySelection, [selected, data]);
  useEffect(() => { // coalesce rapid slider events into one paint update per frame
    const id = requestAnimationFrame(applyHeat);
    return () => cancelAnimationFrame(id);
  }, [hour, showHeat, data]);

  return <div ref={el} className="map" />;
}

export const levelLegend = LEVEL_NAMES.map((n, i) => ({ name: n, color: LEVEL_COLORS[i] }));
