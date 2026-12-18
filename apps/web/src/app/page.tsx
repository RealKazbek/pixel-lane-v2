"use client";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import SnowOverlay, { SnowIntensity } from "./components/SnowOverlay";
import { WinterCityLayer, RoadGeoFeature } from "./winter3d/WinterCityLayer";
import "maplibre-gl/dist/maplibre-gl.css";
import { Play, Pause, Square, Activity, Info, Maximize2, Minimize2, RotateCcw, MonitorPlay } from "lucide-react";

if (typeof window !== "undefined") {
  maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js");
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8002";
const WS_URL = API_URL.replace(/^http/, "ws");
const LOCAL_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#0b1020" } }],
};
const ONLINE_STYLE = "https://tiles.openfreemap.org/styles/dark";

const CAR_SVG = `data:image/svg+xml;utf8,${encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="40" viewBox="0 0 24 40"><rect x="3" y="2" width="18" height="36" rx="5" fill="#ffffff" stroke="#0f172a" stroke-width="2"/><rect x="5" y="9" width="14" height="9" rx="2" fill="#1e293b"/></svg>'
)}`;

const STATUS_RU: Record<string, string> = {
  idle: "Ожидание запуска",
  preparing_routes: "Подготовка маршрутов",
  initializing_sumo: "Инициализация SUMO",
  running: "Симуляция запущена",
  paused: "Пауза",
  completed: "Завершено",
  error: "Ошибка",
};

type PanelData = {
  active_vehicles: number;
  completed_trips: number;
  avg_speed_mps: number;
  mean_wait_s: number;
  total_queue?: number;
  edges?: Record<string, [number, number, number, number]>;
  tls: Record<string, { greens?: Record<string, number>; reason?: string; state?: string }>;
};

export default function Home() {
  const [network, setNetwork] = useState("almaty_city");
  const [difficulty, setDifficulty] = useState("hard");
  const [mode, setMode] = useState("compare");
  const [viewMode, setViewMode] = useState<"split" | "fixed" | "adaptive">("split");
  const [speed, setSpeed] = useState(10);
  const [simDateTime, setSimDateTime] = useState("2026-12-18T08:30");
  const [demandProfile, setDemandProfile] = useState("auto");
  const [winterMode, setWinterMode] = useState(false);
  const [snowIntensity, setSnowIntensity] = useState<SnowIntensity>("light");
  const [holidayDecor, setHolidayDecor] = useState(true);
  const [winterLighting, setWinterLighting] = useState<"auto" | "day" | "night">("auto");
  const [showWinterMenu, setShowWinterMenu] = useState(false);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("pixel_lane_winter");
      if (saved) {
        const p = JSON.parse(saved);
        if (typeof p.winterMode === "boolean") setWinterMode(p.winterMode);
        if (p.snowIntensity) setSnowIntensity(p.snowIntensity);
        if (typeof p.holidayDecor === "boolean") setHolidayDecor(p.holidayDecor);
        if (p.winterLighting) setWinterLighting(p.winterLighting);
      }
    } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(
        "pixel_lane_winter",
        JSON.stringify({ winterMode, snowIntensity, holidayDecor, winterLighting })
      );
    } catch { /* ignore */ }
  }, [winterMode, snowIntensity, holidayDecor, winterLighting]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [status, setStatus] = useState("idle");
  const [timeS, setTimeS] = useState(0);
  const [panels, setPanels] = useState<Record<string, PanelData>>({});
  const [selectedTls, setSelectedTls] = useState<string | null>(null);
  const [selectedRoad, setSelectedRoad] = useState<Record<string, string | number> | null>(null);
  const [useOnlineBasemap, setUseOnlineBasemap] = useState(false);
  const [useGui, setUseGui] = useState(false);
  const [is3D, setIs3D] = useState(true);
  const [presentationMode, setPresentationMode] = useState(false);
  const baseGeoRef = useRef<GeoJSON.FeatureCollection | null>(null);

  const leftRef = useRef<HTMLDivElement | null>(null);
  const rightRef = useRef<HTMLDivElement | null>(null);
  const mapsRef = useRef<Record<string, maplibregl.Map>>({});
  const boundsRef = useRef<maplibregl.LngLatBounds | null>(null);
  const syncingRef = useRef(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPresentationMode(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/api/v1/networks/${network}/geojson`)
      .then((r) => r.json())
      .then((geo) => {
        if (cancelled) return;
        baseGeoRef.current = geo.roads;
        const coords: [number, number][] = [];
        for (const f of geo.roads.features || []) {
          for (const c of f.geometry.coordinates || []) coords.push(c);
        }
        const bounds = coords.length
          ? coords.reduce((b, c) => b.extend(c), new maplibregl.LngLatBounds(coords[0], coords[0]))
          : null;
        boundsRef.current = bounds;

        const addSimLayers = (m: maplibregl.Map) => {
          if (useOnlineBasemap && m.getSource("openmaptiles") && !m.getLayer("3d-buildings")) {
            m.addLayer({
              id: "3d-buildings",
              source: "openmaptiles",
              "source-layer": "building",
              type: "fill-extrusion",
              minzoom: 13,
              paint: {
                "fill-extrusion-color": "#1e293b",
                "fill-extrusion-height": ["coalesce", ["get", "render_height"], 18],
                "fill-extrusion-opacity": 0.75,
              },
            });
          }
          if (!m.getSource("roads")) {
            m.addSource("roads", { type: "geojson", data: geo.roads });
            m.addLayer({
              id: "roads-casing",
              type: "line",
              source: "roads",
              layout: { "line-cap": "round", "line-join": "round" },
              paint: { "line-color": "#0f172a", "line-width": ["interpolate", ["linear"], ["zoom"], 12, 4, 16, 9] },
            });
            m.addLayer({
              id: "roads-line",
              type: "line",
              source: "roads",
              layout: { "line-cap": "round", "line-join": "round" },
              paint: {
                "line-color": [
                  "match",
                  ["coalesce", ["get", "congestion"], 0],
                  0, "#22c55e",
                  1, "#eab308",
                  2, "#f97316",
                  3, "#ef4444",
                  4, "#991b1b",
                  "#475569",
                ],
                "line-width": ["interpolate", ["linear"], ["zoom"], 12, 2.5, 16, 6.5],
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
                "circle-color": "#f59e0b",
                "circle-stroke-width": 1.5,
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
            zoom: 13.5,
            pitch: is3D ? 48 : 0,
            bearing: is3D ? -15 : 0,
          });
          m.on("error", () => {
            if (useOnlineBasemap) setUseOnlineBasemap(false);
          });
          m.on("style.load", () => {
            if (bounds) m.fitBounds(bounds, { padding: 36, duration: 0, pitch: is3D ? 48 : 0, bearing: is3D ? -15 : 0 });
            addSimLayers(m);
            if (winterMode && bounds && geo?.roads?.features?.length) {
              const c = bounds.getCenter();
              const isNightMode = winterLighting === "night";
              const wLayer = new WinterCityLayer([c.lng, c.lat], geo.roads.features as RoadGeoFeature[], isNightMode, holidayDecor);
              if (m.getLayer("roads-line")) m.addLayer(wLayer, "roads-line");
              else m.addLayer(wLayer);
            }
          });
          m.on("click", "tls-pts", (e: maplibregl.MapLayerMouseEvent) => {
            const tid = e.features?.[0]?.properties?.tls_id;
            if (tid) setSelectedTls(tid);
          });
          m.on("click", "roads-line", (e: maplibregl.MapLayerMouseEvent) => {
            const props = e.features?.[0]?.properties;
            if (props) setSelectedRoad(props as Record<string, string | number>);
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
          const src = m?.getSource("roads") as maplibregl.GeoJSONSource | undefined;
          if (src && baseGeoRef.current && pdata.edges) {
            src.setData({
              type: "FeatureCollection",
              features: baseGeoRef.current.features.map((f) => {
                const eid = f.properties?.sumo_edge_id as string;
                const est = pdata.edges?.[eid];
                return {
                  ...f,
                  properties: {
                    ...f.properties,
                    congestion: est ? est[0] : 0,
                    speed_kmh: est ? est[1] : 50,
                    veh_count: est ? est[2] : 0,
                    halting: est ? est[3] : 0,
                  },
                };
              }),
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
      body: JSON.stringify({ network, difficulty, mode, duration_s: 3600, speed_multiplier: speed, use_gui: useGui, start_datetime: simDateTime, demand_profile: demandProfile }),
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
    Object.values(mapsRef.current).forEach((m) =>
      m.fitBounds(boundsRef.current!, { padding: 36, duration: 300, pitch: is3D ? 48 : 0, bearing: is3D ? -15 : 0 })
    );
  };

  const fix = panels.fixed;
  const adp = panels.pl_atc_v3 || panels.pl_atc_v4;
  const waitDiff = fix && adp && fix.mean_wait_s > 0 ? (((adp.mean_wait_s - fix.mean_wait_s) / fix.mean_wait_s) * 100).toFixed(1) : null;

  return (
    <div className={`flex h-screen flex-col text-slate-100 ${winterMode && winterLighting === "day" ? "bg-slate-900" : "bg-[#090d16]"}`}>
      {winterMode && <SnowOverlay intensity={snowIntensity} />}
      {showWinterMenu && (
        <div className="fixed right-4 top-16 z-50 w-64 rounded-xl border border-sky-800/70 bg-slate-900/95 p-3 text-xs shadow-xl backdrop-blur">
          <div className="mb-2 flex items-center justify-between font-semibold text-sky-200">
            <span>❄️ Winter Edition</span>
            <button onClick={() => setWinterMode(!winterMode)} className={`rounded px-2 py-0.5 ${winterMode ? "bg-sky-600 text-white" : "bg-slate-700 text-slate-300"}`}>
              {winterMode ? "ON" : "OFF"}
            </button>
          </div>
          <div className="space-y-2">
            <label className="flex items-center justify-between">
              <span className="text-slate-400">Снег:</span>
              <select value={snowIntensity} onChange={(e) => setSnowIntensity(e.target.value as SnowIntensity)} className="rounded bg-slate-800 px-2 py-1 text-slate-200">
                <option value="off">Выкл</option>
                <option value="light">Легкий</option>
                <option value="medium">Средний</option>
                <option value="heavy">Сильный</option>
              </select>
            </label>
            <label className="flex items-center justify-between">
              <span className="text-slate-400">Декор (ёлки/снеговики):</span>
              <input type="checkbox" checked={holidayDecor} onChange={(e) => setHolidayDecor(e.target.checked)} />
            </label>
            <label className="flex items-center justify-between">
              <span className="text-slate-400">Освещение:</span>
              <select value={winterLighting} onChange={(e) => setWinterLighting(e.target.value as "auto" | "day" | "night")} className="rounded bg-slate-800 px-2 py-1 text-slate-200">
                <option value="auto">Авто</option>
                <option value="day">День</option>
                <option value="night">Ночь</option>
              </select>
            </label>
          </div>
        </div>
      )}
      <header className="flex h-14 flex-nowrap items-center justify-between gap-2 overflow-x-auto border-b border-slate-800 bg-[#0f172a] px-3 text-xs">
        <div className="flex items-center gap-3">
          <Activity className="h-5 w-5 text-emerald-400" />
          <span className="font-bold tracking-wide">PIXEL LANE V2</span>
          <span className="rounded bg-slate-800 px-2.5 py-1 font-mono text-sky-300">t = {timeS} с</span>
          <span className="rounded bg-slate-800 px-2.5 py-1 text-amber-300">{STATUS_RU[status] || status}</span>
          {waitDiff !== null && (
            <span className={`rounded px-2.5 py-1 font-semibold ${Number(waitDiff) <= 0 ? "bg-emerald-900/60 text-emerald-300" : "bg-rose-900/60 text-rose-300"}`}>
              Разница ожидания: {Number(waitDiff) > 0 ? `+${waitDiff}%` : `${waitDiff}%`}
            </span>
          )}
          {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
        {!presentationMode && (
          <div className="flex flex-wrap items-center gap-2">
            <select value={network} onChange={(e) => setNetwork(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
              <option value="almaty_single">Один перекрёсток (1 TLS)</option>
              <option value="almaty_corridor">Коридор Алматы (4 TLS)</option>
              <option value="almaty_district">Район Алматы (25 TLS)</option>
              <option value="almaty_city">Алматы — 142 светофора</option>
            </select>
            <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
              <option value="easy">Низкая нагрузка (1000)</option>
              <option value="normal">Средняя нагрузка (3000)</option>
              <option value="hard">Высокая нагрузка (6000)</option>
              <option value="extreme">Экстремальная (8000)</option>
            </select>
            <select value={mode} onChange={(e) => setMode(e.target.value)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
              <option value="compare">Сравнение алгоритмов</option>
              <option value="fixed">Только фиксированный</option>
              <option value="pl_atc_v3">Только PL-ATC V3</option>
              <option value="pl_atc_v4">Только PL-ATC V4</option>
            </select>
            <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5">
              <option value={1}>1x</option>
              <option value={2}>2x</option>
              <option value={5}>5x</option>
              <option value={10}>10x</option>
              <option value={50}>Max (50x)</option>
            </select>
            <input
              type="datetime-local"
              value={simDateTime}
              onChange={(e) => setSimDateTime(e.target.value)}
              title="Виртуальное время старта (Asia/Almaty)"
              className="h-9 rounded border border-slate-700 bg-slate-800 px-2 text-xs text-slate-200"
            />
            <select
              value={demandProfile}
              onChange={(e) => setDemandProfile(e.target.value)}
              title="Профиль спроса (Synthetic)"
              className="h-9 rounded border border-slate-700 bg-slate-800 px-2 text-xs text-slate-200"
            >
              <option value="auto">Профиль: Авто (Asia/Almaty)</option>
              <option value="morning_rush">Утренний час пик (1.35x)</option>
              <option value="evening_rush">Вечерний час пик (1.45x)</option>
              <option value="weekend">Выходные</option>
              <option value="night">Ночь (0.15x)</option>
            </select>
            <button onClick={() => setShowWinterMenu(!showWinterMenu)} className={`h-9 rounded border px-2.5 text-xs ${winterMode ? "border-sky-500 bg-sky-900/50 text-sky-200" : "border-slate-700 bg-slate-800 hover:bg-slate-700"}`}>
              ❄️ Зима {winterMode ? "Вкл" : "Выкл"}
            </button>
            <button onClick={() => setUseGui(!useGui)} className={`h-9 rounded border px-2.5 ${useGui ? "border-emerald-600 bg-emerald-900/50 text-emerald-200" : "border-slate-700 bg-slate-800 hover:bg-slate-700"}`}>
              {useGui ? "SUMO GUI: Вкл" : "SUMO GUI: Выкл"}
            </button>
            <button onClick={() => setUseOnlineBasemap(!useOnlineBasemap)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
              {useOnlineBasemap ? "Онлайн-карта" : "Офлайн-карта"}
            </button>
            <button onClick={resetCamera} className="flex h-9 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
              <RotateCcw className="h-3.5 w-3.5" /> Вся сеть
            </button>
            <button onClick={() => setIs3D(!is3D)} className="h-9 rounded border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700">
              {is3D ? "3D-вид" : "Вид сверху"}
            </button>
            <button onClick={() => setPresentationMode(true)} className="flex h-9 items-center gap-1 rounded border border-sky-700 bg-sky-900/50 px-2.5 text-sky-200 hover:bg-sky-800/60">
              <MonitorPlay className="h-3.5 w-3.5" /> Режим презентации
            </button>
            <button onClick={startSim} disabled={!!sessionId} className="flex h-9 items-center gap-1.5 rounded bg-emerald-600 px-3 font-medium hover:bg-emerald-500 disabled:opacity-50">
              <Play className="h-4 w-4" /> Запустить
            </button>
            <button onClick={togglePause} className="flex h-9 items-center gap-1.5 rounded bg-amber-600 px-3 font-medium hover:bg-amber-500">
              <Pause className="h-4 w-4" /> {paused ? "Продолжить" : "Пауза"}
            </button>
            <button onClick={stopSim} className="flex h-9 items-center gap-1.5 rounded bg-rose-600 px-3 font-medium hover:bg-rose-500">
              <Square className="h-4 w-4" /> Остановить
            </button>
            {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
        )}
      </header>

      <div className={`grid flex-1 gap-1 p-1 ${viewMode === "split" && mode === "compare" ? "grid-cols-1 md:grid-cols-2" : "grid-cols-1"}`}>
        {viewMode !== "adaptive" && (
          <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
            <div className="flex items-center justify-between bg-slate-900/95 px-3 py-1.5 text-sm">
              <span className="font-semibold text-cyan-300">Обычные светофоры</span>
              <div className="flex items-center gap-3 font-mono text-xs">
                <span>На дорогах: {fix?.active_vehicles ?? 0}</span>
                <span>Очередь: {fix?.total_queue ?? 0}</span>
                <span>Ожидание: {fix?.mean_wait_s ?? 0} с</span>
                <span>Скорость: {((fix?.avg_speed_mps ?? 0) * 3.6).toFixed(1)} км/ч</span>
                <span>Завершено: {fix?.completed_trips ?? 0}</span>
                <button onClick={() => setViewMode(viewMode === "fixed" ? "split" : "fixed")} className="text-slate-400 hover:text-white">
                  {viewMode === "fixed" ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
                </button>
                {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
              {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
            <div ref={leftRef} className="flex-1" />
            {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
        )}
        {viewMode !== "fixed" && mode === "compare" && (
          <div className="relative flex flex-col overflow-hidden rounded border border-slate-800">
            <div className="flex items-center justify-between bg-slate-900/95 px-3 py-1.5 text-sm">
              <span className="font-semibold text-emerald-300">Адаптивные светофоры PL-ATC</span>
              <div className="flex items-center gap-3 font-mono text-xs">
                <span>На дорогах: {adp?.active_vehicles ?? 0}</span>
                <span>Очередь: {adp?.total_queue ?? 0}</span>
                <span>Ожидание: {adp?.mean_wait_s ?? 0} с</span>
                <span>Скорость: {((adp?.avg_speed_mps ?? 0) * 3.6).toFixed(1)} км/ч</span>
                <span>Завершено: {adp?.completed_trips ?? 0}</span>
                <button onClick={() => setViewMode(viewMode === "adaptive" ? "split" : "adaptive")} className="text-slate-400 hover:text-white">
                  {viewMode === "adaptive" ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
                </button>
                {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
              {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
            <div ref={rightRef} className="flex-1" />
            {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
        )}
        {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>

      {selectedTls && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1 font-semibold text-sky-300">
              <Info className="h-4 w-4" /> Инспектор светофора: {selectedTls}
            </span>
            <button onClick={() => setSelectedTls(null)} className="text-slate-400 hover:text-white">Закрыть</button>
            {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
          <p className="mt-1 text-slate-300">
            {adp?.tls?.[selectedTls]?.reason || "Нажмите «Запустить» для просмотра решений алгоритма в реальном времени."}
          </p>
          {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
      )}
      {selectedRoad && (
        <div className="border-t border-slate-800 bg-slate-900 px-4 py-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-emerald-300">
              Дорога: {selectedRoad.name || selectedRoad.sumo_edge_id}
            </span>
            <button onClick={() => setSelectedRoad(null)} className="text-slate-400 hover:text-white">Закрыть</button>
          </div>
          <p className="mt-1 font-mono text-xs text-slate-300">
            ТС: {selectedRoad.veh_count ?? 0} | Скорость: {selectedRoad.speed_kmh ?? 50} км/ч | Очередь: {selectedRoad.halting ?? 0}
          </p>
        </div>
      )}
    </div>
  );
}
