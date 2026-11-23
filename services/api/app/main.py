import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Pixel Lane V2 API", version="0.1.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET"], allow_headers=["*"])

class Intersection(BaseModel):
    id: str
    name: str
    location: str

class Metrics(BaseModel):
    intersection_id: str
    vehicle_count: int
    avg_wait_seconds: float
    congestion_level: str
    data_source: str

# Explicit fixtures: do not interpret these values as observed traffic data.
INTERSECTIONS = [Intersection(id="demo-1", name="Demo intersection", location="Almaty")]

@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/api/v1/intersections", response_model=list[Intersection])
def intersections() -> list[Intersection]:
    return INTERSECTIONS

@app.get("/api/v1/intersections/{intersection_id}/metrics", response_model=Metrics)
def metrics(intersection_id: str) -> Metrics:
    if intersection_id not in {x.id for x in INTERSECTIONS}:
        raise HTTPException(status_code=404, detail="Intersection not found")
    return Metrics(intersection_id=intersection_id, vehicle_count=142, avg_wait_seconds=37.5, congestion_level="moderate", data_source="synthetic_demo")
