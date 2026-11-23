"use client";
import { useEffect, useState } from "react";
import { Activity, CarFront, Clock3, TrafficCone } from "lucide-react";

type Intersection = { id: string; name: string; location: string };
type Metrics = { intersection_id: string; vehicle_count: number; avg_wait_seconds: number; congestion_level: string; data_source: string };
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export default function Home() {
  const [sites,setSites] = useState<Intersection[]>([]);
  const [selected,setSelected] = useState("");
  const [metrics,setMetrics] = useState<Metrics|null>(null);
  const [error,setError] = useState("");
  useEffect(()=>{ fetch(`${API}/api/v1/intersections`).then(r=>{if(!r.ok)throw Error('API unavailable');return r.json()}).then((data:Intersection[])=>{setSites(data);setSelected(data[0]?.id??"")}).catch(()=>setError("Cannot reach API. Check Docker services."));},[]);
  useEffect(()=>{if(!selected)return;fetch(`${API}/api/v1/intersections/${selected}/metrics`).then(r=>{if(!r.ok)throw Error('Metrics unavailable');return r.json()}).then(setMetrics).catch(()=>setError("Cannot load metrics"));},[selected]);
  return <main className="min-h-screen p-6 md:p-12 max-w-6xl mx-auto">
    <header className="flex items-center gap-3 mb-10"><span className="rounded-xl bg-emerald-500/15 p-3 text-emerald-400"><TrafficCone size={28}/></span><div><h1 className="text-3xl font-bold">Pixel Lane <span className="text-emerald-400">V2</span></h1><p className="text-slate-400 text-sm">Intelligent traffic control · Graduation project</p></div></header>
    <section className="mb-8"><p className="text-xs text-amber-300 uppercase tracking-wider mb-2">Prototype — synthetic sample data</p><h2 className="text-xl font-semibold mb-3">Intersection overview</h2><select aria-label="Intersection" className="bg-slate-900 border border-slate-700 rounded-lg p-3 w-full md:w-96" value={selected} onChange={e=>setSelected(e.target.value)}>{sites.map(s=><option key={s.id} value={s.id}>{s.name} — {s.location}</option>)}</select></section>
    {error && <p role="alert" className="text-red-400 mb-4">{error}</p>}
    <div className="grid md:grid-cols-3 gap-4 mb-8">{[["Vehicles detected",metrics?.vehicle_count??"—",CarFront],["Average wait (s)",metrics?.avg_wait_seconds??"—",Clock3],["Congestion",metrics?.congestion_level??"—",Activity]].map(([label,value,Icon],i)=>{const IconComponent=Icon as typeof Activity;return <article className="bg-slate-900 border border-slate-800 rounded-2xl p-6" key={i}><IconComponent className="text-emerald-400 mb-4"/><p className="text-slate-400 text-sm">{String(label)}</p><p className="text-3xl font-bold mt-1">{String(value)}</p></article>})}</div>
    <section className="bg-slate-900 border border-slate-800 rounded-2xl p-6"><h2 className="font-semibold mb-2">Next milestone</h2><p className="text-slate-400">Connect reproducible video counts to the API, then compare fixed-time and adaptive control with SUMO. No real traffic-light hardware is controlled by this application.</p></section>
  </main>;
}
