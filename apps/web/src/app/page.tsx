"use client";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  Activity,
  BarChart3,
  GitCompare,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  Settings,
  Snowflake,
  Square,
  Sun,
  Moon,
  X,
} from "lucide-react";
import SnowOverlay, { SnowIntensity } from "./components/SnowOverlay";
import { WinterCityLayer, RoadGeoFeature, ParkGeoFeature } from "./winter3d/WinterCityLayer";

if (typeof window !== "undefined") {
  maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js");
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8002";
const WS_URL = API_URL.replace(/^http/, "ws");

const ONLINE_STYLE = "https://tiles.openfreemap.org/styles/dark";
const OFFLINE_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#0e172a" } }],
};

interface SimMetrics {
  active_vehicles: number;
  halting_vehicles: number;
  avg_wait_s: number;
  avg_speed_mps: number;
  arrived_total: number;
}

function computeCongestionIndex(m: SimMetrics | null): string {
  if (!m || m.active_vehicles <= 0) return "0.0";
  const speedRatio = Math.min(Math.max(m.avg_speed_mps / 13.89, 0), 1);
  const speedPenalty = (1 - speedRatio) * 6.5;
  const haltPenalty = Math.min(m.halting_vehicles / Math.max(m.active_vehicles, 1), 1) * 3.5;
  return Math.min(Math.max(speedPenalty + haltPenalty, 0), 10).toFixed(1);
}

export default function DashboardPage() {
  const [network, setNetwork] = useState("almaty_city");
  const [difficulty, setDifficulty] = useState("extreme");
  const [compareMode, setCompareMode] = useState(false);
  const [speed, setSpeed] = useState(10);
  const [durationS, setDurationS] = useState(3600);
  const [seed, setSeed] = useState(42);
  const [simDateTime, setSimDateTime] = useState("2026-12-18T08:30");
  const [demandProfile, setDemandProfile] = useState("auto");
  const [useGui, setUseGui] = useState(false);
  const [useOnlineBasemap, setUseOnlineBasemap] = useState(true);
  const [is3D, setIs3D] = useState(true);
  const [winterMode, setWinterMode] = useState(true);
  const [snowIntensity, setSnowIntensity] = useState<SnowIntensity>("light");
  const [winterLighting, setWinterLighting] = useState<"day" | "night">("night");

  const [showSettings, setShowSettings] = useState(false);
  const [showStats, setShowStats] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [status, setStatus] = useState("idle");
  const [paused, setPaused] = useState(false);
  const [timeS, setTimeS] = useState(0);
  const [adp, setAdp] = useState<SimMetrics | null>(null);
  const [fix, setFix] = useState<SimMetrics | null>(null);

  const primaryMapRef = useRef<HTMLDivElement>(null);
  const compareMapRef = useRef<HTMLDivElement>(null);
  const mapsRef = useRef<maplibregl.Map[]>([]);
  const boundsRef = useRef<maplibregl.LngLatBounds | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetch(`${API_URL}/api/v1/networks/${network}/geojson`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`geojson ${r.status}`))))
        .catch((err) => {
          console.error("Failed to load geojson:", err);
          return { roads: { type: "FeatureCollection", features: [] }, tls: { type: "FeatureCollection", features: [] } };
        }),
      fetch(`${API_URL}/api/v1/networks/${network}/city-context`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`city-context ${r.status}`))))
        .catch(() => ({ buildings: { type: "FeatureCollection", features: [] }, parks: { type: "FeatureCollection", features: [] } })),
    ])
      .then(([geo, ctx]) => {
        if (cancelled) return;
        const coords: [number, number][] = [];
        for (const f of geo.roads?.features || []) {
          for (const c of f.geometry?.coordinates || []) coords.push(c);
        }
        let bounds: maplibregl.LngLatBounds | null = null;
        if (coords.length > 0) {
          bounds = new maplibregl.LngLatBounds(coords[0], coords[0]);
          for (const c of coords) bounds.extend(c);
        }
        boundsRef.current = bounds;

        mapsRef.current.forEach((m) => m.remove());
        mapsRef.current = [];

        const containers = compareMode
          ? [primaryMapRef.current, compareMapRef.current]
          : [primaryMapRef.current];

        containers.forEach((el) => {
          if (!el) return;
          const m = new maplibregl.Map({
            container: el,
            style: useOnlineBasemap ? ONLINE_STYLE : OFFLINE_STYLE,
            center: bounds ? bounds.getCenter() : [76.9286, 43.2567],
            zoom: 12,
            pitch: is3D ? 48 : 0,
            bearing: is3D ? -15 : 0,
          });
          m.on("load", () => {
            if (winterMode) {
              const styleLayers = m.getStyle()?.layers || [];
              for (const layer of styleLayers) {
                if (layer.type === "background") {
                  m.setPaintProperty(
                    layer.id,
                    "background-color",
                    winterLighting === "day" ? "#cbd5e1" : "#0e172a"
                  );
                } else if (
                  layer.type === "fill" &&
                  /park|grass|wood|forest|green/i.test(layer.id)
                ) {
                  m.setPaintProperty(
                    layer.id,
                    "fill-color",
                    winterLighting === "day" ? "#bbf7d0" : "#1e3a4c"
                  );
                }
              }
            }
            if (useOnlineBasemap && m.getSource("openmaptiles") && !m.getLayer("3d-buildings")) {
              m.addLayer({
                id: "3d-buildings",
                source: "openmaptiles",
                "source-layer": "building",
                type: "fill-extrusion",
                minzoom: 12,
                paint: {
                  "fill-extrusion-color": winterMode
                    ? winterLighting === "night"
                      ? "#1e293b"
                      : "#cbd5e1"
                    : "#334155",
                  "fill-extrusion-height": ["coalesce", ["get", "render_height"], 12],
                  "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
                  "fill-extrusion-opacity": 0.85,
                },
              });
            }
            if (m.getLayer("bg")) {
              m.setPaintProperty(
                "bg",
                "background-color",
                winterMode && winterLighting === "day" ? "#cbd5e1" : "#0e172a"
              );
            }
            m.addSource("parks", { type: "geojson", data: ctx.parks });
            m.addLayer({
              id: "parks-fill",
              type: "fill",
              source: "parks",
              paint: {
                "fill-color": winterMode && winterLighting === "day" ? "#bbf7d0" : "#1e3a4c",
                "fill-opacity": 0.75,
              },
            });
            m.addSource("roads", { type: "geojson", data: geo.roads });
            m.addLayer({
              id: "roads-casing",
              type: "line",
              source: "roads",
              layout: { "line-cap": "round", "line-join": "round" },
              paint: {
                "line-color": "#0f172a",
                "line-width": ["interpolate", ["exponential", 1.5], ["zoom"], 10, 2, 14, 7, 17, 18],
              },
            });
            m.addLayer({
              id: "roads-line",
              type: "line",
              source: "roads",
              layout: { "line-cap": "round", "line-join": "round" },
              paint: {
                "line-color": "#22c55e",
                "line-width": ["interpolate", ["exponential", 1.5], ["zoom"], 10, 1, 14, 3.5, 17, 10],
              },
            });
            m.addSource("buildings", { type: "geojson", data: ctx.buildings });
            m.addLayer({
              id: "buildings-3d",
              type: "fill-extrusion",
              source: "buildings",
              paint: {
                "fill-extrusion-color": winterMode && winterLighting === "night"
                  ? [
                      "match",
                      ["get", "variant"],
                      0, "#1e293b",
                      1, "#24344d",
                      2, "#2a3f5f",
                      3, "#1b2838",
                      4, "#283852",
                      "#1e293b",
                    ]
                  : [
                      "match",
                      ["get", "variant"],
                      0, "#fde68a",
                      1, "#fecaca",
                      2, "#bfdbfe",
                      3, "#d9f99d",
                      4, "#e9d5ff",
                      "#f8fafc",
                    ],
                "fill-extrusion-height": ["get", "height"],
                "fill-extrusion-base": 0,
                "fill-extrusion-opacity": 0.92,
              },
            });
            m.addSource("tls", { type: "geojson", data: geo.tls });
            m.addLayer({
              id: "tls-pts",
              type: "circle",
              source: "tls",
              paint: { "circle-radius": 4, "circle-color": "#f59e0b", "circle-stroke-width": 1, "circle-stroke-color": "#000" },
            });
            if (bounds) {
              m.fitBounds(bounds, { padding: 36, duration: 0, pitch: is3D ? 48 : 0, bearing: is3D ? -15 : 0 });
            }
            if (winterMode && bounds && geo.roads?.features?.length) {
              const c = bounds.getCenter();
              const wLayer = new WinterCityLayer(
                [c.lng, c.lat],
                geo.roads.features as RoadGeoFeature[],
                winterLighting === "night",
                true,
                (ctx.parks?.features || []) as ParkGeoFeature[]
              );
              m.addLayer(wLayer, "roads-line");
            }
          });
          mapsRef.current.push(m);
        });
      })
      .catch((err) => {
        console.error("Map initialization failed:", err);
      });

    return () => {
      cancelled = true;
      mapsRef.current.forEach((m) => m.remove());
      mapsRef.current = [];
    };
  }, [network, compareMode, is3D, winterMode, winterLighting, useOnlineBasemap]);

  useEffect(() => {
    if (!sessionId) return;
    const ws = new WebSocket(`${WS_URL}/ws/simulation/${sessionId}`);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (typeof msg.time_s === "number") setTimeS(msg.time_s);
        if (msg.status) setStatus(msg.status);
        const adpPanel = msg.panels?.adaptive ?? msg.adaptive;
        if (adpPanel) {
          setAdp({
            active_vehicles: adpPanel.active_vehicles ?? 0,
            halting_vehicles: adpPanel.total_queue ?? adpPanel.halting_vehicles ?? 0,
            avg_wait_s: adpPanel.mean_wait_s ?? adpPanel.avg_wait_s ?? 0,
            avg_speed_mps: adpPanel.avg_speed_mps ?? 0,
            arrived_total: adpPanel.completed_trips ?? adpPanel.arrived_total ?? 0,
          });
        }
        const fixPanel = msg.panels?.fixed ?? msg.fixed;
        if (fixPanel) {
          setFix({
            active_vehicles: fixPanel.active_vehicles ?? 0,
            halting_vehicles: fixPanel.total_queue ?? fixPanel.halting_vehicles ?? 0,
            avg_wait_s: fixPanel.mean_wait_s ?? fixPanel.avg_wait_s ?? 0,
            avg_speed_mps: fixPanel.avg_speed_mps ?? 0,
            arrived_total: fixPanel.completed_trips ?? fixPanel.arrived_total ?? 0,
          });
        }
      } catch { /* ignore */ }
    };
    return () => ws.close();
  }, [sessionId]);

  const startSim = async () => {
    const res = await fetch(`${API_URL}/api/v1/simulation/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        network,
        difficulty,
        mode: compareMode ? "compare" : "adaptive",
        duration_s: durationS,
        seed,
        speed_multiplier: speed,
        use_gui: useGui,
        start_datetime: simDateTime,
        demand_profile: demandProfile,
      }),
    });
    if (res.ok) {
      const data = await res.json();
      setSessionId(data.session_id);
      setStatus("running");
      setPaused(false);
    }
  };

  const togglePause = async () => {
    if (!sessionId) return;
    await fetch(`${API_URL}/api/v1/simulation/${sessionId}/${paused ? "resume" : "pause"}`, { method: "POST" });
    setPaused(!paused);
  };

  const stopSim = async () => {
    if (!sessionId) return;
    await fetch(`${API_URL}/api/v1/simulation/${sessionId}/stop`, { method: "POST" });
    setStatus("stopped");
  };

  const resetCamera = () => {
    if (!boundsRef.current) return;
    mapsRef.current.forEach((m) =>
      m.fitBounds(boundsRef.current!, { padding: 36, duration: 300, pitch: is3D ? 48 : 0, bearing: is3D ? -15 : 0 })
    );
  };

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen().catch(() => {});
      setIsFullscreen(false);
    }
  };

  return (
    <div className="flex h-screen flex-col bg-[#090d16] text-slate-100 overflow-hidden">
      {/* Minimal Single-Row Header (~56px) */}
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-800/80 bg-[#0f172a] px-4 text-xs">
        <div className="flex items-center gap-3">
          <Activity className="h-4 w-4 text-emerald-400" />
          <span className="font-bold tracking-wider text-white">PIXEL LANE</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-sky-300">t = {timeS}s</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 text-amber-300 uppercase">{status}</span>
          <span className="hidden md:inline text-slate-400 font-mono">{simDateTime.replace("T", " ")} (Asia/Almaty)</span>
        </div>

        <div className="flex items-center gap-2">
          <button onClick={startSim} disabled={status === "running" || status === "INITIALIZING_SUMO"} title="Start Simulation" className="flex h-8 items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 px-3 font-medium text-white transition">
            <Play className="h-3.5 w-3.5" /> Start
          </button>
          <button onClick={togglePause} disabled={!sessionId} title="Pause / Resume" className="flex h-8 items-center gap-1 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 px-2.5 text-slate-200 border border-slate-700">
            <Pause className="h-3.5 w-3.5" />
          </button>
          <button onClick={stopSim} disabled={!sessionId} title="Stop Simulation" className="flex h-8 items-center gap-1 rounded-lg bg-slate-800 hover:bg-rose-900/60 disabled:opacity-40 px-2.5 text-slate-200 border border-slate-700">
            <Square className="h-3.5 w-3.5" />
          </button>

          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} title="Simulation Speed" className="h-8 rounded-lg border border-slate-700 bg-slate-800 px-2 text-slate-200">
            <option value={1}>1x</option>
            <option value={5}>5x</option>
            <option value={10}>10x</option>
            <option value={50}>Max</option>
          </select>

          <button
            onClick={() => setCompareMode(!compareMode)}
            className={`flex h-8 items-center gap-1.5 rounded-lg border px-2.5 transition ${
              compareMode ? "border-indigo-500 bg-indigo-600/20 text-indigo-200" : "border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700"
            }`}
          >
            <GitCompare className="h-3.5 w-3.5" />
            <span>{compareMode ? "Single PL-ATC" : "Compare with FIXED"}</span>
          </button>

          <button onClick={() => setShowSettings(!showSettings)} title="Simulation Settings" className="flex h-8 items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-2.5 text-slate-200">
            <Settings className="h-3.5 w-3.5" />
          </button>
          <button onClick={toggleFullscreen} title="Fullscreen" className="flex h-8 items-center rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-2.5 text-slate-200">
            {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>
      </header>

      {/* Main Map Workspace (>85% height) */}
      <main className="relative flex flex-1 overflow-hidden">
        {winterMode && <SnowOverlay intensity={snowIntensity} />}

        {/* Primary PL-ATC Map */}
        <div className="relative flex-1 h-full">
          <div ref={primaryMapRef} className="h-full w-full" />
          <div className="pointer-events-none absolute left-3 top-3 rounded-lg bg-slate-900/85 border border-slate-800 px-3 py-1.5 text-xs font-semibold text-emerald-400 backdrop-blur">
            PL-ATC (Adaptive)
          </div>
        </div>

        {/* Optional FIXED Comparison Map */}
        {compareMode && (
          <div className="relative flex-1 h-full border-l border-slate-800">
            <div ref={compareMapRef} className="h-full w-full" />
            <div className="pointer-events-none absolute left-3 top-3 rounded-lg bg-slate-900/85 border border-slate-800 px-3 py-1.5 text-xs font-semibold text-sky-400 backdrop-blur">
              FIXED (Baseline)
            </div>
          </div>
        )}

        {/* Floating Map Controls (Top Right) */}
        <div className="absolute right-3 top-3 z-30 flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900/90 p-1.5 text-xs backdrop-blur">
          <button onClick={() => setIs3D(!is3D)} className="rounded-lg px-2.5 py-1 hover:bg-slate-800 text-slate-200">
            {is3D ? "3D" : "2D"}
          </button>
          <button onClick={() => setWinterMode(!winterMode)} className={`flex items-center gap-1 rounded-lg px-2.5 py-1 ${winterMode ? "bg-sky-600/30 text-sky-200" : "hover:bg-slate-800 text-slate-300"}`}>
            <Snowflake className="h-3.5 w-3.5" /> Winter
          </button>
          {winterMode && (
            <button onClick={() => setWinterLighting(winterLighting === "night" ? "day" : "night")} className="rounded-lg p-1.5 hover:bg-slate-800 text-amber-300" title="Day / Night">
              {winterLighting === "night" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
            </button>
          )}
          <button onClick={resetCamera} title="Reset Camera" className="rounded-lg p-1.5 hover:bg-slate-800 text-slate-300">
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>

        {/* Collapsible Live Statistics Panel (Bottom Left) */}
        <div className="absolute bottom-3 left-3 z-30 rounded-xl border border-slate-800 bg-slate-900/90 p-3 text-xs backdrop-blur min-w-[260px]">
          <div className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 font-semibold text-slate-200">
              <BarChart3 className="h-3.5 w-3.5 text-emerald-400" /> Live Traffic Metrics
            </span>
            <button onClick={() => setShowStats(!showStats)} className="text-slate-400 hover:text-white">
              {showStats ? "Hide" : "Show"}
            </button>
          </div>
          {showStats && (
            <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5 text-slate-300">
              <span>Congestion Index:</span>
              <span className="font-mono font-semibold text-amber-300">{computeCongestionIndex(adp)} / 10</span>
              <span>Active Vehicles:</span>
              <span className="font-mono text-white">{adp?.active_vehicles ?? 0}</span>
              <span>Avg Speed:</span>
              <span className="font-mono text-white">{((adp?.avg_speed_mps ?? 0) * 3.6).toFixed(1)} km/h</span>
              <span>Avg Wait:</span>
              <span className="font-mono text-white">{(adp?.avg_wait_s ?? 0).toFixed(1)} s</span>
              <span>Queue (Halting):</span>
              <span className="font-mono text-white">{adp?.halting_vehicles ?? 0}</span>
              <span>Completed Trips:</span>
              <span className="font-mono text-emerald-400">{adp?.arrived_total ?? 0}</span>
              {compareMode && fix && (
                <>
                  <span className="col-span-2 mt-1 border-t border-slate-800 pt-1 text-sky-400 font-semibold">
                    FIXED Baseline: {computeCongestionIndex(fix)}/10 • Wait {fix.avg_wait_s.toFixed(1)}s
                  </span>
                </>
              )}
            </div>
          )}
        </div>

        {/* Settings Drawer */}
        {showSettings && (
          <aside className="absolute right-0 top-0 bottom-0 z-40 w-80 border-l border-slate-800 bg-slate-900/95 p-4 text-xs backdrop-blur overflow-y-auto space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span className="font-semibold text-sm text-white">Simulation Settings</span>
              <button onClick={() => setShowSettings(false)} className="text-slate-400 hover:text-white"><X className="h-4 w-4" /></button>
            </div>
            <div className="space-y-3">
              <label className="block">
                <span className="text-slate-400">Road Network</span>
                <select value={network} onChange={(e) => setNetwork(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200">
                  <option value="almaty_city">Almaty City (142 TLS)</option>
                  <option value="almaty_full">Almaty Full (All 8 Districts)</option>
                  <option value="almaty_district">Almaty District</option>
                  <option value="almaty_corridor">Almaty Corridor</option>
                  <option value="grid3x3">Grid 3x3</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-400">Traffic Intensity</span>
                <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200">
                  <option value="light">Light</option>
                  <option value="normal">Normal</option>
                  <option value="extreme">Extreme (6000)</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-400">Demand Profile (Synthetic)</span>
                <select value={demandProfile} onChange={(e) => setDemandProfile(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200">
                  <option value="auto">Auto (Asia/Almaty)</option>
                  <option value="morning_rush">Morning Rush (1.35x)</option>
                  <option value="evening_rush">Evening Rush (1.45x)</option>
                  <option value="weekend">Weekend</option>
                  <option value="night">Night (0.15x)</option>
                </select>
              </label>
              <label className="block">
                <span className="text-slate-400">Virtual Start Time (Asia/Almaty)</span>
                <input type="datetime-local" value={simDateTime} onChange={(e) => setSimDateTime(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200" />
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="text-slate-400">Duration (s)</span>
                  <input type="number" value={durationS} onChange={(e) => setDurationS(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200" />
                </label>
                <label className="block">
                  <span className="text-slate-400">Seed</span>
                  <input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200" />
                </label>
              </div>
              <label className="block">
                <span className="text-slate-400">Snow Intensity</span>
                <select value={snowIntensity} onChange={(e) => setSnowIntensity(e.target.value as SnowIntensity)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200">
                  <option value="off">Off</option>
                  <option value="light">Light</option>
                  <option value="medium">Medium</option>
                  <option value="heavy">Heavy</option>
                </select>
              </label>
              <div className="pt-3 border-t border-slate-800">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  Advanced Developer Settings
                </p>
                <label className="flex items-center justify-between mb-2">
                  <span className="text-slate-300">Online Basemap (OpenFreeMap)</span>
                  <input type="checkbox" checked={useOnlineBasemap} onChange={(e) => setUseOnlineBasemap(e.target.checked)} />
                </label>
                <label className="flex items-center justify-between">
                  <span className="text-slate-300">SUMO GUI (Native)</span>
                  <input type="checkbox" checked={useGui} onChange={(e) => setUseGui(e.target.checked)} />
                </label>
              </div>
            </div>
          </aside>
        )}
      </main>
    </div>
  );
}
