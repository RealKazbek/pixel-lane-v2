"use client";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Play, Pause, Square, Activity, Info } from "lucide-react";

if (typeof window !== "undefined") {
  maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js");
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const WS_URL = API_URL.replace(/^http/, "ws");

type PanelData = {
  active_vehicles: number;
  completed_trips: number;
  avg_speed_mps: number;
  mean_wait_s: number;
  vehicles: [number, number, number][];
  tls: Record<string, { greens?: Record<string, number>; reason?: string; state?: string }>;
};

export default function Home() {
  const [network, setNetwork] = useState("almaty_district");
  const [difficulty, setDifficulty] = useState("normal");
  const [mode, setMode] = useState("compare");
  const [speed, setSpeed] = useState(5);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [status, setStatus] = useState("idle");
  const [timeS, setTimeS] = useState(0);
  const [panels, setPanels] = useState<Record<string, PanelData>>({});
  const [selectedTls, setSelectedTls] = useState<string | null>(null);

  const leftRef = useRef<HTMLDivElement | null>(null);
  const rightRef = useRef<HTMLDivElement | null>(null);
  const mapsRef = useRef<Record<string, maplibregl.Map>>({});

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/api/v1/networks/${network}/geojson`)
      .then((r) => r.json())
      .then((geo) => {
        if (cancelled) return;
        const initMap = (container: HTMLDivElement | null, key: string) => {
          if (!container) return;
          if (mapsRef.current[key]) mapsRef.current[key].remove();
          const m = new maplibregl.Map({
            container,
            style: { version: 8, sources: {}, layers: [{ id: "bg", type: "background", paint: { "background-color": "#0b1020" } }] },
            center: [76.945, 43.238],
            zoom: network === "almaty_single" ? 16 : network === "almaty_city" ? 13 : 14.2,
          });
          m.on("load", () => {
            m.addSource("roads", { type: "geojson", data: geo.roads });
            m.addLayer({ id: "roads-line", type: "line", source: "roads", paint: { "line-color": "#334155", "line-width": 2.5 } });
            m.addSource("tls", { type: "geojson", data: geo.tls });
            m.addLayer({ id: "tls-pts", type: "circle", source: "tls", paint: { "circle-radius": 6, "circle-color": "#38bdf8", "circle-stroke-width": 1.5, "circle-stroke-color": "#fff" } });
            m.addSource("vehicles", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
            m.addLayer({
              id: "vehicles-pts",
              type: "circle",
              source: "vehicles",
              paint: {
                "circle-radius": 4,
                "circle-color": ["interpolate", ["linear"], ["get", "speed"], 0, "#ef4444", 4, "#f97316", 8, "#eab308", 12, "#22c55e"],
              },
            });
            m.on("click", "tls-pts", (e: maplibregl.MapLayerMouseEvent) => {
              const tid = e.features?.[0]?.properties?.tls_id;
              if (tid) setSelectedTls(tid);
            });
          });
          mapsRef.current[key] = m;
        };
        initMap(leftRef.current, "fixed");
        if (mode === "compare") initMap(rightRef.current, "pl_atc_v3");
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [network, mode]);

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
              features: pdata.vehicles.map(([lon, lat, spd]) => ({
                type: "Feature",
                geometry: { type: "Point", coordinates: [lon, lat] },
                properties: { speed: spd },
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
  };

  return (
    <div className="flex h-screen flex-col bg-[#0b1020] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-2 text-xs">
        <div className="flex items-center gap-2 font-semibold">
          <Activity className="h-4 w-4 text-sky-400" />
          <span>PIXEL LANE V2 — Almaty Live SUMO</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 text-sky-300">t = {timeS}s</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 text-amber-300">{status}</span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={network} onChange={(e) => setNetwork(e.target.value)} className="rounded bg-slate-800 px-2 py-1">
            <option value="almaty_single">Almaty Single (1 TLS)</option>
            <option value="almaty_corridor">Almaty Corridor (4 TLS)</option>
            <option value="almaty_district">Almaty District (25 TLS)</option>
            <option value="almaty_city">Almaty City (142 TLS)</option>
          </select>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="rounded bg-slate-800 px-2 py-1">
            <option value="easy">EASY (1000)</option>
            <option value="normal">NORMAL (3000)</option>
            <option value="hard">HARD (6000)</option>
            <option value="extreme">EXTREME (8000)</option>
          </select>
          <select value={mode} onChange={(e) => setMode(e.target.value)} className="rounded bg-slate-800 px-2 py-1">
            <option value="compare">Compare (Fixed vs PL-ATC V3)</option>
            <option value="fixed">Fixed Only</option>
            <option value="pl_atc_v3">PL-ATC V3 Only</option>
            <option value="pl_atc_v4">PL-ATC V4 Only</option>
          </select>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="rounded bg-slate-800 px-2 py-1">
            <option value={1}>1x</option>
            <option value={5}>5x</option>
            <option value={10}>10x</option>
            <option value={50}>Max</option>
          </select>
          <button onClick={startSim} className="flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 font-medium hover:bg-emerald-500">
            <Play className="h-3 w-3" /> Start
          </button>
          <button onClick={togglePause} className="flex items-center gap-1 rounded bg-amber-600 px-2.5 py-1 font-medium hover:bg-amber-500">
            <Pause className="h-3 w-3" /> {paused ? "Resume" : "Pause"}
          </button>
          <button onClick={stopSim} className="flex items-center gap-1 rounded bg-rose-600 px-2.5 py-1 font-medium hover:bg-rose-500">
            <Square className="h-3 w-3" /> Stop
          </button>
        </div>
      </header>

      <div className="grid flex-1 grid-cols-1 gap-1 p-1 md:grid-cols-2">
        <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
          <div className="flex justify-between bg-slate-900/90 px-3 py-1 text-xs">
            <span className="font-semibold text-teal-300">LEFT: Fixed Control</span>
            <span>Active: {panels.fixed?.active_vehicles ?? 0} | Wait: {panels.fixed?.mean_wait_s ?? 0}s | Speed: {panels.fixed?.avg_speed_mps ?? 0} m/s</span>
          </div>
          <div ref={leftRef} className="flex-1" />
        </div>
        {mode === "compare" && (
          <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
            <div className="flex justify-between bg-slate-900/90 px-3 py-1 text-xs">
              <span className="font-semibold text-emerald-300">RIGHT: PL-ATC Adaptive</span>
              <span>Active: {panels.pl_atc_v3?.active_vehicles ?? 0} | Wait: {panels.pl_atc_v3?.mean_wait_s ?? 0}s | Speed: {panels.pl_atc_v3?.avg_speed_mps ?? 0} m/s</span>
            </div>
            <div ref={rightRef} className="flex-1" />
          </div>
        )}
      </div>

      {selectedTls && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1 font-semibold text-sky-300">
              <Info className="h-3.5 w-3.5" /> TLS Inspector: {selectedTls}
            </span>
            <button onClick={() => setSelectedTls(null)} className="text-slate-400 hover:text-white">Close</button>
          </div>
          <p className="mt-1 text-slate-300">
            {panels.pl_atc_v3?.tls?.[selectedTls]?.reason || "Click Start to stream live PL-ATC controller decisions."}
          </p>
        </div>
      )}
    </div>
  );
}
