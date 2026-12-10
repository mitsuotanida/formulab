"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import api from "@/lib/api";
import { LEVEL_NAMES, type RATracking } from "@/lib/types";
import { RadarChart, PolarGrid, PolarAngleAxis, Radar, ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, BarChart, Bar, CartesianGrid } from "recharts";
import { clsx } from "clsx";

interface Detail {
  metrics: Record<string, any>;
  timeline: Array<{ id: string; created_at: string; exercise: string; tier: string; attempt_number: number; score: number; pct_variables: number; pct_objective: number; pct_constraints: number; pct_classification: number; hints_used: number; time_spent_sec: number | null; xp_earned: number; error_codes: string[]; overall: string; content: string }>;
  per_exercise: Array<{ exercise: string; tier: string; attempts: number; first_score: number; best_score: number; attempts_to_pass: number | null }>;
  error_counts: Array<{ code: string; label: string; count: number }>;
}

export default function StudentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [d, setD] = useState<Detail | null>(null);
  const [ra, setRa] = useState<RATracking[]>([]);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    api.get(`/admin/students/${id}/detail`).then((r) => setD(r.data));
    api.get(`/ra-tracking/${id}`).then((r) => setRa(r.data.data)).catch(() => {});
  }, [id]);

  if (!d) return <div className="animate-pulse text-foreground-muted">Cargando...</div>;
  const m = d.metrics;
  const curve = d.timeline.map((t, i) => ({ n: i + 1, score: t.score }));
  const comps = [
    { name: "Variables", v: m.pct_variables }, { name: "Func. objetivo", v: m.pct_objective },
    { name: "Restricciones", v: m.pct_constraints }, { name: "Clasificación", v: m.pct_classification },
  ].map((c) => ({ ...c, v: c.v ?? 0 }));
  const kpis = [
    ["Envíos", m.n_submissions], ["Puntaje prom.", m.avg_score ?? "—"], ["1er intento prom.", m.avg_first_attempt_score ?? "—"],
    ["Aprobados", `${m.n_exercises_passed}/${m.n_exercises_attempted}`], ["Intentos p/aprobar", m.avg_attempts_to_pass ?? "—"],
    ["Mejora media", m.avg_improvement == null ? "—" : `+${m.avg_improvement}`], ["Tiempo prom. (s)", m.avg_time_sec ?? "—"],
    ["Pistas usadas", m.total_hints_used], ["Días activos", m.active_days], ["Días en el límite diario", m.days_hit_daily_limit],
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="card flex items-center gap-6 flex-wrap">
        <div className="w-16 h-16 rounded-xl bg-primary/20 flex items-center justify-center text-3xl font-bold text-primary">{m.name[0]}</div>
        <div>
          <h1 className="text-xl font-bold">{m.name} <span className="text-xs font-mono text-foreground-muted">({m.student_code})</span></h1>
          <p className="text-foreground-muted">{m.email}</p>
          <div className="flex gap-4 mt-1 flex-wrap text-sm">
            <span className="text-primary">{LEVEL_NAMES[m.level]}</span><span className="text-accent font-mono">{m.xp.toLocaleString()} XP</span>
            <span className="text-accent-warn">🔥 {m.streak} días</span>
            <span className="text-foreground-muted">{m.research_consent ? "✔ consentimiento de investigación" : "sin consentimiento de investigación"}</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {kpis.map(([l, v]) => <div key={l as string} className="card py-4 text-center"><p className="text-xl font-bold font-mono">{v as string}</p><p className="text-[11px] text-foreground-muted mt-1">{l}</p></div>)}
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="card"><h2 className="font-semibold mb-3">Evolución de puntajes (por envío)</h2>
          <ResponsiveContainer width="100%" height={200}><LineChart data={curve}><CartesianGrid stroke="#2A2A3D" /><XAxis dataKey="n" stroke="#9CA3AF" /><YAxis domain={[0, 100]} stroke="#9CA3AF" /><Tooltip contentStyle={{ background: "#13131A", border: "1px solid #2A2A3D" }} /><Line dataKey="score" stroke="#6366F1" strokeWidth={2} dot /></LineChart></ResponsiveContainer></div>
        <div className="card"><h2 className="font-semibold mb-3">Dominio por componente (% promedio)</h2>
          <ResponsiveContainer width="100%" height={200}><BarChart data={comps} layout="vertical"><CartesianGrid stroke="#2A2A3D" /><XAxis type="number" domain={[0, 100]} stroke="#9CA3AF" /><YAxis dataKey="name" type="category" width={100} stroke="#9CA3AF" /><Tooltip contentStyle={{ background: "#13131A", border: "1px solid #2A2A3D" }} /><Bar dataKey="v" fill="#10B981" radius={4} /></BarChart></ResponsiveContainer></div>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="card"><h2 className="font-semibold mb-3">Errores recurrentes</h2>
          {d.error_counts.length === 0 ? <p className="text-sm text-foreground-muted">Sin errores registrados.</p> : <ul className="space-y-2">{d.error_counts.slice(0, 8).map((e) => (
            <li key={e.code} className="flex items-center gap-3 text-sm"><span className="font-mono text-xs bg-surface-2 rounded px-2 py-0.5">{e.code}</span><span className="flex-1">{e.label}</span><span className="font-mono text-foreground-muted">{e.count}</span></li>))}</ul>}</div>
        {ra.length > 0 && <div className="card"><h2 className="font-semibold mb-3">Resultados de aprendizaje</h2>
          <ResponsiveContainer width="100%" height={200}><RadarChart data={ra.map((r) => ({ ra: `RA${r.ra_id}`, value: Math.round(r.success_rate * 100) }))}><PolarGrid stroke="#2A2A3D" /><PolarAngleAxis dataKey="ra" tick={{ fill: "#9CA3AF", fontSize: 12 }} /><Radar dataKey="value" stroke="#6366F1" fill="#6366F1" fillOpacity={0.2} /></RadarChart></ResponsiveContainer></div>}
      </div>

      <div className="card p-0 overflow-x-auto"><div className="px-6 py-4 border-b border-border"><h2 className="font-semibold">Ejercicios</h2></div>
        <table className="w-full text-sm"><thead><tr className="border-b border-border">{["Ejercicio", "Nivel", "Envíos", "1er puntaje", "Mejor", "Intentos p/aprobar"].map((h) => <th key={h} className="text-left px-4 py-2 text-xs text-foreground-muted uppercase">{h}</th>)}</tr></thead>
          <tbody>{d.per_exercise.map((p, i) => <tr key={i} className="border-b border-border last:border-0"><td className="px-4 py-2">{p.exercise}</td><td className="px-4 py-2 text-foreground-muted">{p.tier}</td><td className="px-4 py-2 font-mono">{p.attempts}</td><td className="px-4 py-2 font-mono">{p.first_score}</td><td className={clsx("px-4 py-2 font-mono font-semibold", p.best_score >= 70 ? "text-accent" : "text-accent-warn")}>{p.best_score}</td><td className="px-4 py-2 font-mono">{p.attempts_to_pass ?? "—"}</td></tr>)}</tbody></table></div>

      <div className="card p-0"><div className="px-6 py-4 border-b border-border"><h2 className="font-semibold">Línea de tiempo de envíos</h2></div>
        {d.timeline.slice().reverse().map((t) => (
          <div key={t.id} className="border-b border-border last:border-0">
            <button onClick={() => setOpen(open === t.id ? null : t.id)} className="w-full text-left px-6 py-3 flex items-center gap-4 hover:bg-surface-2 text-sm flex-wrap">
              <span className="text-xs text-foreground-muted w-36">{new Date(t.created_at).toLocaleString("es-CL")}</span>
              <span className="flex-1 min-w-[10rem]">{t.exercise} <span className="text-foreground-muted">· intento {t.attempt_number}</span></span>
              <span className={clsx("font-mono font-bold", t.score >= 70 ? "text-accent" : "text-accent-warn")}>{t.score}</span>
              <span className="text-xs text-foreground-muted font-mono">{t.error_codes.join(" ")}</span>
            </button>
            {open === t.id && <div className="px-6 pb-4 space-y-2 text-sm"><p className="text-foreground-muted">{t.overall}</p>
              <p className="text-xs text-foreground-muted">V {t.pct_variables}% · FO {t.pct_objective}% · R {t.pct_constraints}% · Clasif. {t.pct_classification}% · pistas {t.hints_used} · {t.time_spent_sec ?? "—"} s · +{t.xp_earned} XP</p>
              <pre className="bg-surface-2 border border-border rounded-lg p-3 text-xs font-mono whitespace-pre-wrap">{t.content}</pre></div>}
          </div>))}
      </div>
    </div>
  );
}
