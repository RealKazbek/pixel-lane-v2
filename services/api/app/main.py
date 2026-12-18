"""FastAPI backend for Pixel Lane V2 real-time SUMO simulation dashboard."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .sim_manager import NET_DIR, manager

app = FastAPI(title="Pixel Lane V2 API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartSimRequest(BaseModel):
    network: str = "almaty_district"
    difficulty: str = "normal"
    mode: str = "compare"
    duration_s: int = 3600
    seed: int = 42
    speed_multiplier: float = 5.0
    use_gui: bool = False
    start_datetime: str | None = None
    demand_profile: str = "auto"
    warmup_s: int = 0


class DemandImportRequest(BaseModel):
    format: str = "json"  # json | csv
    content: str


class SpeedRequest(BaseModel):
    speed_multiplier: float


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/demand/profiles")
def get_demand_profiles() -> dict:
    from services.simulation.time_demand import (
        WEEKDAY_HOURLY_PROFILE,
        WEEKEND_HOURLY_PROFILE,
        get_demand_multiplier,
        parse_almaty_datetime,
    )
    now_almaty = parse_almaty_datetime(None)
    return {
        "timezone": "Asia/Almaty",
        "current_almaty_time": now_almaty.isoformat(),
        "current_multiplier": get_demand_multiplier(now_almaty, "auto"),
        "weekday_hourly": WEEKDAY_HOURLY_PROFILE,
        "weekend_hourly": WEEKEND_HOURLY_PROFILE,
    }


@app.post("/api/v1/demand/import")
def import_historical_demand(req: DemandImportRequest) -> dict:
    from services.simulation.time_demand import (
        parse_historical_demand_csv,
        parse_historical_demand_json,
    )
    if req.format == "csv":
        slots = parse_historical_demand_csv(req.content)
    else:
        slots = parse_historical_demand_json(req.content)
    return {
        "imported_count": len(slots),
        "slots": [{"timestamp": s.timestamp_iso, "multiplier": s.multiplier, "origin": s.data_origin} for s in slots],
    }


@app.get("/api/v1/networks/{network}/geojson")
def network_geojson(network: str) -> dict:
    net_path = NET_DIR / f"{network}.net.xml"
    if not net_path.exists():
        raise HTTPException(status_code=404, detail="Network not found")
    from services.simulation.geojson_export import export_network_geojson

    out_dir = Path("/tmp/pixel_lane_geojson")
    paths = export_network_geojson(net_path, out_dir)
    return {
        "roads": json.loads(paths["roads"].read_text(encoding="utf-8")),
        "tls": json.loads(paths["tls"].read_text(encoding="utf-8")),
    }


@app.post("/api/v1/simulation/start")
def start_simulation(req: StartSimRequest) -> dict:
    sid = manager.start_session(
        network=req.network,
        difficulty=req.difficulty,
        mode=req.mode,
        duration_s=req.duration_s,
        seed=req.seed,
        speed_multiplier=req.speed_multiplier,
        use_gui=req.use_gui,
    )
    return {"session_id": sid}


@app.post("/api/v1/simulation/{session_id}/pause")
def pause_simulation(session_id: str) -> dict:
    sess = manager.sessions.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.paused = True
    return {"paused": True}


@app.post("/api/v1/simulation/{session_id}/resume")
def resume_simulation(session_id: str) -> dict:
    sess = manager.sessions.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.paused = False
    return {"paused": False}


@app.post("/api/v1/simulation/{session_id}/stop")
def stop_simulation(session_id: str) -> dict:
    sess = manager.sessions.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.stopped = True
    return {"stopped": True}


@app.post("/api/v1/simulation/{session_id}/speed")
def set_speed(session_id: str, req: SpeedRequest) -> dict:
    sess = manager.sessions.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.speed_multiplier = req.speed_multiplier
    return {"speed_multiplier": req.speed_multiplier}


@app.websocket("/ws/simulation/{session_id}")
async def ws_simulation(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    try:
        while True:
            sess = manager.sessions.get(session_id)
            if not sess:
                await websocket.send_json({"error": "Session not found", "stopped": True})
                break
            if sess.latest_frame:
                await websocket.send_json(sess.latest_frame)
            if sess.stopped:
                break
            await asyncio.sleep(0.15)
    except WebSocketDisconnect:
        pass
