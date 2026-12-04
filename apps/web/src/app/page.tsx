"use client";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Play, Pause, Square, Activity, Info, Maximize2, Minimize2, Layers, Compass, RotateCcw } from "lucide-react";

if (typeof window !== "undefined") {
  maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js");
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const WS_URL = API_URL.replace(/^http/, "ws");
const LOCAL_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#0b1020" } }],
};
const ONLINE_STYLE = "https://tiles.openfreemap.org/styles/dark";

type PanelData = {
  active_vehicles: number;
  completed_trips: number;
  avg_speed_mps: number;
  mean_wait_s: number;
  total_queue?: number;
  vehicles: [number, number, number, number?][];
  tls: Record<string, { greens?: Record<string, number>; reason?: string; state?: string }>;
};

export default function Home() {
  const [network, setNetwork] = useState("almaty_city");
  const [difficulty, setDifficulty] = useState("hard");
  const [mode, setMode] = useState("compare");
  const [viewMode, setViewMode] = useState<"split" | "fixed" | "adaptive">("split");
  const [speed, setSpeed] = useState(10);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [status, setStatus] = useState("idle");
  const [timeS, setTimeS] = useState(0);
  const [panels, setPanels] = useState<Record<string, PanelData>>({});
  const [selectedTls, setSelectedTls] = useState<string | null>(null);
  const [showVehicles, setShowVehicles] = useState(true);
  const [useOnlineBasemap, setUseOnlineBasemap] = useState(false);
  const [is3D, setIs3D] = useState(false);

  const leftRef = useRef<HTMLDivElement | null>(null);
  const rightRef = useRef<HTMLDivElement | null>(null);
  const mapsRef = useRef<Record<string, maplibregl.Map>>({});
  const boundsRef = useRef<maplibregl.LngLatBounds | null>(null);
  const syncingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/api/v1/networks/${network}/geojson`)
      .then((r) => r.json())
      .then((geo) => {
        if (cancelled) return;
        const coords: [number, number][] = [];
        for (const f of geo.roads.features || []) {
          for (const c of f.geometry.coordinates || []) coords.push(c);
        }
        const bounds = coords.length
          ? coords.reduce((b, c) => b.extend(c), new maplibregl.LngLatBounds(coords[0], coords[0]))
          : null;
        boundsRef.current = bounds;

        const addSimLayers = (m: maplibregl.Map, key: string) => {
          if (!m.getSource("roads")) {
            m.addSource("roads", { type: "geojson", data: geo.roads });
            m.addLayer({
              id: "roads-line",
              type: "line",
              source: "roads",
              paint: {
                "line-color": key === "fixed" ? "#38bdf8" : "#34d399",
                "line-opacity": 0.75,
                "line-width": ["interpolate", ["linear"], ["zoom"], 12, 1.8, 16, 4.5],
              },
            });
          }
          if (!m.getSource("tls")) {
            m.addSource("tls", { type: "geojson", data: geo.tls });
            m.addLayer({
              id: "tls-pts",
              type: "circle",
              source: "tls",
              paint: {
                "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 4, 16, 7],
                "circle-color": "#fbbf24",
                "circle-stroke-width": 1.5,
                "circle-stroke-color": "#0f172a",
              },
            });
          }
          if (!m.getSource("vehicles")) {
            m.addSource("vehicles", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
            m.addLayer({
              id: "vehicles-pts",
              type: "circle",
              source: "vehicles",
              paint: {
                "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 3, 16, 6],
                "circle-color": ["interpolate", ["linear"], ["get", "speed"], 0, "#ef4444", 4, "#f97316", 8, "#eab308", 12, "#22c55e"],
                "circle-stroke-width": 0.5,
                "circle-stroke-color": "#090d16",
              },
            });
          }
        };

        const initMap = (container: HTMLDivElement | null, key: string, otherKey: string) => {
          if (!container) return;
          if (mapsRef.current[key]) mapsRef.current[key].remove();
          const m = new maplibregl.Map({
            container,
            style: useOnlineBasemap ? ONLINE_STYLE : LOCAL_STYLE,
            center: [76.942, 43.242],
            zoom: 13,
            pitch: is3D ? 45 : 0,
          });
          m.on("error", () => {
            if (useOnlineBasemap) setUseOnlineBasemap(false);
          });
          m.on("style.load", () => {
            if (bounds) m.fitBounds(bounds, { padding: 36, duration: 0 });
            addSimLayers(m, key);
          });
          m.on("click", "tls-pts", (e: maplibregl.MapLayerMouseEvent) => {
            const tid = e.features?.[0]?.properties?.tls_id;
            if (tid) setSelectedTls(tid);
          });
          m.on("move", () => {
            if (syncingRef.current) return;
            const other = mapsRef.current[otherKey];
            if (!other) return;
            syncingRef.current = true;
            other.jumpTo({ center: m.getCenter(), zoom: m.getZoom(), bearing: m.getBearing(), pitch: m.getPitch() });
            syncingRef.current = false;
          });
          mapsRef.current[key] = m;
        };

        if (viewMode !== "adaptive") initMap(leftRef.current, "fixed", "pl_atc_v3");
        if (viewMode !== "fixed" && mode === "compare") initMap(rightRef.current, "pl_atc_v3", "fixed");
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [network, mode, viewMode, is3D, useOnlineBasemap]);

  useEffect(() => {
    Object.values(mapsRef.current).forEach((m) => {
      if (m.getLayer("vehicles-pts")) m.setLayoutProperty("vehicles-pts", "visibility", showVehicles ? "visible" : "none");
    });
  }, [showVehicles]);

  useEffect(() => {
    if (!sessionId) return;
    const ws = new WebSocket(`${WS_URL}/ws/simulation/${sessionId}`);
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.status) setStatus(msg.status);
      if (msg.time_s !== undefined) setTimeS(msg.time_s);
      if (msg.panels) {
        setPanels(msg.panels);
        Object.entries(msg.panels as Record<string, PanelData>).forEach(([algo, pdata]) => {
          const m = mapsRef.current[algo] || mapsRef.current["fixed"];
          const src = m?.getSource("vehicles") as maplibregl.GeoJSONSource | undefined;
          if (src) {
            src.setData({
              type: "FeatureCollection",
              features: pdata.vehicles.map(([lon, lat, spd, ang]) => ({
                type: "Feature",
                geometry: { type: "Point", coordinates: [lon, lat] },
                properties: { speed: spd, angle: ang ?? 0 },
              })),
            });
          }
        });
      }
    };
    return () => ws.close();
  }, [sessionId]);

  const startSim = async () => {
    const res = await fetch(`${API_URL}/api/v1/simulation/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ network, difficulty, mode, duration_s: 3600, speed_multiplier: speed }),
    });
    const data = await res.json();
    setSessionId(data.session_id);
    setPaused(false);
  };

  const togglePause = async () => {
    if (!sessionId) return;
    await fetch(`${API_URL}/api/v1/simulation/${sessionId}/${paused ? "resume" : "pause"}`, { method: "POST" });
    setPaused(!paused);
  };

  const stopSim = async () => {
    if (!sessionId) return;
    await fetch(`${API_URL}/api/v1/simulation/${sessionId}/stop`, { method: "POST" });
    setSessionId(null);
    setStatus("idle");
  };

  const resetCamera = () => {
    if (!boundsRef.current) return;
    Object.values(mapsRef.current).forEach((m) => m.fitBounds(boundsRef.current!, { padding: 36, duration: 300 }));
  };

  const fix = panels.fixed;
  const adp = panels.pl_atc_v3 || panels.pl_atc_v4;
  const waitDiff = fix && adp && fix.mean_wait_s > 0 ? (((adp.mean_wait_s - fix.mean_wait_s) / fix.mean_wait_s) * 100).toFixed(1) : null;

  return (
    <div className="flex h-screen flex-col bg-[#090d16] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-[#0f172a] px-4 py-2.5 text-sm">
        <div className="flex items-center gap-3">
          <Activity className="h-5 w-5 text-emerald-400" />
          <span className="font-bold tracking-wide">PIXEL LANE V2</span>
          <span className="rounded bg-slate-800 px-2.5 py-1 font-mono text-sky-300">t = {timeS}s</span>
          <span className="rounded bg-slate-800 px-2.5 py-1 text-amber-300">{status}</span>
          {waitDiff !== null && (
            <span className={`rounded px-2.5 py-1 font-semibold ${Number(waitDiff) <= 0 ? "bg-emerald-900/60 text-emerald-300" : "bg-rose-900/60 text-rose-300"}`}>
              Wait Δ: {Number(waitDiff) > 0 ? `+${waitDiff}%` : `${waitDiff}%`}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={network} onChange={(e) => setNetwork(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
            <option value="almaty_single">Almaty Single (1 TLS)</option>
            <option value="almaty_corridor">Almaty Corridor (4 TLS)</option>
            <option value="almaty_district">Almaty District (25 TLS)</option>
            <option value="almaty_city">Almaty City (142 TLS)</option>
          </select>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
            <option value="easy">EASY (1000)</option>
            <option value="normal">NORMAL (3000)</option>
            <option value="hard">HARD (6000)</option>
            <option value="extreme">EXTREME (8000)</option>
          </select>
          <select value={mode} onChange={(e) => setMode(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
            <option value="compare">Compare (Fixed vs PL-ATC V3)</option>
            <option value="fixed">Fixed Only</option>
            <option value="pl_atc_v3">PL-ATC V3 Only</option>
            <option value="pl_atc_v4">PL-ATC V4 Only</option>
          </select>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
            <option value={1}>1x</option>
            <option value={5}>5x</option>
            <option value={10}>10x</option>
            <option value={50}>Max</option>
          </select>
          <button onClick={() => setUseOnlineBasemap(!useOnlineBasemap)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
            {useOnlineBasemap ? "Online Map" : "Offline Map"}
          </button>
          <button onClick={resetCamera} className="flex h-9 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
            <RotateCcw className="h-3.5 w-3.5" /> Fit
          </button>
          <button onClick={() => setIs3D(!is3D)} className="flex h-9 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
            <Compass className="h-3.5 w-3.5" /> {is3D ? "2D" : "3D"}
          </button>
          <button onClick={() => setShowVehicles(!showVehicles)} className="flex h-9 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
            <Layers className="h-3.5 w-3.5" /> {showVehicles ? "Hide Veh" : "Show Veh"}
          </button>
          <button onClick={startSim} disabled={!!sessionId} className="flex h-9 items-center gap-1.5 rounded bg-emerald-600 px-3 font-medium hover:bg-emerald-500 disabled:opacity-50">
            <Play className="h-4 w-4" /> Start
          </button>
          <button onClick={togglePause} className="flex h-9 items-center gap-1.5 rounded bg-amber-600 px-3 font-medium hover:bg-amber-500">
            <Pause className="h-4 w-4" /> {paused ? "Resume" : "Pause"}
          </button>
          <button onClick={stopSim} className="flex h-9 items-center gap-1.5 rounded bg-rose-600 px-3 font-medium hover:bg-rose-500">
            <Square className="h-4 w-4" /> Stop
          </button>
        </div>
      </header>

      <div className={`grid flex-1 gap-1 p-1 ${viewMode === "split" && mode === "compare" ? "grid-cols-1 md:grid-cols-2" : "grid-cols-1"}`}>
        {viewMode !== "adaptive" && (
          <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
            <div className="flex items-center justify-between bg-slate-900/95 px-3 py-1.5 text-sm">
              <span className="font-semibold text-cyan-300">LEFT: Fixed Control</span>
              <div className="flex items-center gap-3 font-mono text-xs">
                <span>Active: {fix?.active_vehicles ?? 0}</span>
                <span>Wait: {fix?.mean_wait_s ?? 0}s</span>
                <span>Speed: {((fix?.avg_speed_mps ?? 0) * 3.6).toFixed(1)} km/h</span>
                <span>Done: {fix?.completed_trips ?? 0}</span>
                <button onClick={() => setViewMode(viewMode === "fixed" ? "split" : "fixed")} className="text-slate-400 hover:text-white">
                  {viewMode === "fixed" ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <div ref={leftRef} className="flex-1" />
          </div>
        )}
        {viewMode !== "fixed" && mode === "compare" && (
          <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
            <div className="flex items-center justify-between bg-slate-900/95 px-3 py-1.5 text-sm">
              <span className="font-semibold text-emerald-300">RIGHT: PL-ATC Adaptive</span>
              <div className="flex items-center gap-3 font-mono text-xs">
                <span>Active: {adp?.active_vehicles ?? 0}</span>
                <span>Wait: {adp?.mean_wait_s ?? 0}s</span>
                <span>Speed: {((adp?.avg_speed_mps ?? 0) * 3.6).toFixed(1)} km/h</span>
                <span>Done: {adp?.completed_trips ?? 0}</span>
                <button onClick={() => setViewMode(viewMode === "adaptive" ? "split" : "adaptive")} className="text-slate-400 hover:text-white">
                  {viewMode === "adaptive" ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <div ref={rightRef} className="flex-1" />
          </div>
        )}
      </div>

      {selectedTls && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1 font-semibold text-sky-300">
              <Info className="h-4 w-4" /> TLS Inspector: {selectedTls}
            </span>
            <button onClick={() => setSelectedTls(null)} className="text-slate-400 hover:text-white">Close</button>
          </div>
          <p className="mt-1 text-slate-300">
            {adp?.tls?.[selectedTls]?.reason || "Click Start to stream live PL-ATC controller decisions."}
          </p>
        </div>
      )}
    </div>
  );
}
