"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";
import { downloadCsv } from "@/lib/download";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, BarChart, Bar, Legend } from "recharts";
import { clsx } from "clsx";

interface Summary {
  kpis: Record<string, number | null>;
  learning_curve: Array<{ attempt: string | number; n: number; avg_score: number }>;
  exercise_stats: Array<{ exercise: string; tier: string; model_class: string | null; students: number; submissions: number; avg_first_score: number; avg_score: number; pass_rate: number; avg_attempts_to_pass: number | null; top_errors: { code: string; label: string; count: number }[] }>;
  error_frequency: Array<{ code: string; label: string; count: number; pct_of_submissions: number }>;
  components_by_tier: Array<{ tier: string; n: number; variables: number; objective: number; constraints: number; classification: number }>;
  usage_by_hour: Array<{ hour: number; submissions: number }>;
  usage_by_weekday: Array<{ weekday: string; submissions: number }>;
}

const tip = { contentStyle: { background: "#13131A", border: "1px solid #2A2A3D" } };

export default function ResearchPage() {
  const [s, setS] = useState<Summary | null>(null);
  const [anon, setAnon] = useState(true);
  const [consent, setConsent] = useState(true);
  const [text, setText] = useState(false);

  const [error, setError] = useState<string | null>(null);

  function load() {
    setError(null);
    api.get("/admin/research/summary", { timeout: 45000 })
      .then((r) => setS(r.data))
      .catch((e) => {
        const status = e?.response?.status;
        const detail = e?.response?.data?.detail;
        const msg = typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : e?.message || "Error desconocido";
        setError(status ? `Error ${status}: ${msg}` : msg);
      });
  }
  useEffect(() => { load(); }, []);

  if (error) return (
    <div className="card max-w-xl space-y-3">
      <h1 className="text-lg font-bold">No se pudo cargar el panel de investigación</h1>
      <p className="text-sm text-accent-warn font-mono break-words">{error}</p>
      <p className="text-xs text-foreground-muted">Si dice «Error 401», tu sesión caducó: cierra sesión y vuelve a entrar.</p>
      <button className="btn-primary text-sm" onClick={load}>Reintentar</button>
    </div>
  );
  if (!s) return <div className="animate-pulse text-foreground-muted">Cargando…</div>;
  const k = s.kpis;
  const qs = `anonymize=${anon}&consent_only=${consent}`;

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold">🔬 Investigación y desempeño de la cohorte</h1>
        <p className="text-foreground-muted text-sm mt-1">Variables de aprendizaje y de comportamiento para análisis. La plataforma sigue siendo, ante todo, una herramienta de práctica con retroalimentación.</p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ["Estudiantes", k.students], ["Con consentimiento", k.students_with_consent], ["Activos", k.students_active], ["Envíos evaluados", k.submissions],
          ["Puntaje promedio", k.avg_score], ["Promedio 1er intento", k.avg_first_attempt_score], ["Aprobación 1er intento (%)", k.pass_rate_first_attempt], [`Días-estudiante en el límite (${k.daily_limit}/día)`, k.student_days_at_limit],
        ].map(([l, v]) => <div key={l as string} className="card py-4"><p className="text-2xl font-bold font-mono">{v ?? "—"}</p><p className="text-[11px] text-foreground-muted mt-1">{l}</p></div>)}
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="card"><h2 className="font-semibold mb-1">Curva de aprendizaje</h2><p className="text-xs text-foreground-muted mb-3">Puntaje promedio según el número de intento en un mismo ejercicio.</p>
          <ResponsiveContainer width="100%" height={220}><LineChart data={s.learning_curve}><CartesianGrid stroke="#2A2A3D" /><XAxis dataKey="attempt" stroke="#9CA3AF" /><YAxis domain={[0, 100]} stroke="#9CA3AF" /><Tooltip {...tip} /><Line dataKey="avg_score" name="Puntaje" stroke="#6366F1" strokeWidth={2} dot /></LineChart></ResponsiveContainer></div>
        <div className="card"><h2 className="font-semibold mb-1">Dominio por componente y nivel (%)</h2><p className="text-xs text-foreground-muted mb-3">Dónde se pierden más puntos.</p>
          <ResponsiveContainer width="100%" height={220}><BarChart data={s.components_by_tier}><CartesianGrid stroke="#2A2A3D" /><XAxis dataKey="tier" stroke="#9CA3AF" /><YAxis domain={[0, 100]} stroke="#9CA3AF" /><Tooltip {...tip} /><Legend />
            <Bar dataKey="variables" name="Variables" fill="#6366F1" /><Bar dataKey="objective" name="F. objetivo" fill="#10B981" /><Bar dataKey="constraints" name="Restricciones" fill="#F59E0B" /><Bar dataKey="classification" name="Clasificación" fill="#EF4444" /></BarChart></ResponsiveContainer></div>
      </div>

      <div className="card"><h2 className="font-semibold mb-1">Errores más frecuentes</h2><p className="text-xs text-foreground-muted mb-3">Códigos asignados por la IA (catálogo V/O/C/K/N). % = proporción de envíos donde aparece.</p>
        <div className="space-y-2">{s.error_frequency.length === 0 && <p className="text-sm text-foreground-muted">Aún no hay datos.</p>}{s.error_frequency.slice(0, 12).map((e) => (
          <div key={e.code} className="flex items-center gap-3 text-sm"><span className="font-mono text-xs bg-surface-2 rounded px-2 py-0.5 w-12 text-center">{e.code}</span><span className="w-64 truncate">{e.label}</span>
            <div className="flex-1 h-2 bg-surface-2 rounded-full overflow-hidden"><div className="h-full bg-accent-warn rounded-full" style={{ width: `${Math.min(100, e.pct_of_submissions)}%` }} /></div><span className="font-mono text-xs w-20 text-right text-foreground-muted">{e.count} · {e.pct_of_submissions}%</span></div>))}</div></div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="card"><h2 className="font-semibold mb-3">Uso por hora del día (hora de Chile)</h2>
          <ResponsiveContainer width="100%" height={180}><BarChart data={s.usage_by_hour}><CartesianGrid stroke="#2A2A3D" /><XAxis dataKey="hour" stroke="#9CA3AF" /><YAxis stroke="#9CA3AF" allowDecimals={false} /><Tooltip {...tip} /><Bar dataKey="submissions" name="Envíos" fill="#6366F1" /></BarChart></ResponsiveContainer></div>
        <div className="card"><h2 className="font-semibold mb-3">Uso por día de la semana</h2>
          <ResponsiveContainer width="100%" height={180}><BarChart data={s.usage_by_weekday}><CartesianGrid stroke="#2A2A3D" /><XAxis dataKey="weekday" stroke="#9CA3AF" /><YAxis stroke="#9CA3AF" allowDecimals={false} /><Tooltip {...tip} /><Bar dataKey="submissions" name="Envíos" fill="#10B981" /></BarChart></ResponsiveContainer></div>
      </div>

      <div className="card p-0 overflow-x-auto"><div className="px-6 py-4 border-b border-border"><h2 className="font-semibold">Dificultad real de cada ejercicio</h2><p className="text-xs text-foreground-muted">Útil para recalibrar el orden del camino escalado.</p></div>
        <table className="w-full text-sm"><thead><tr className="border-b border-border">{["Ejercicio", "Nivel", "Tipo", "Estudiantes", "Envíos", "Puntaje 1er intento", "Prom.", "Aprobación %", "Intentos p/aprobar", "Errores top"].map((h) => <th key={h} className="text-left px-4 py-2 text-xs text-foreground-muted uppercase whitespace-nowrap">{h}</th>)}</tr></thead>
          <tbody>{s.exercise_stats.map((e) => <tr key={e.exercise} className="border-b border-border last:border-0"><td className="px-4 py-2">{e.exercise}</td><td className="px-4 py-2 text-foreground-muted">{e.tier}</td><td className="px-4 py-2 text-xs">{e.model_class ?? "—"}</td><td className="px-4 py-2 font-mono">{e.students}</td><td className="px-4 py-2 font-mono">{e.submissions}</td>
            <td className={clsx("px-4 py-2 font-mono", e.avg_first_score >= 70 ? "text-accent" : "text-accent-warn")}>{e.avg_first_score}</td><td className="px-4 py-2 font-mono">{e.avg_score}</td><td className="px-4 py-2 font-mono">{e.pass_rate}</td><td className="px-4 py-2 font-mono">{e.avg_attempts_to_pass ?? "—"}</td><td className="px-4 py-2 text-xs text-foreground-muted">{e.top_errors.map((x) => x.code).join(", ")}</td></tr>)}
            {s.exercise_stats.length === 0 && <tr><td colSpan={10} className="px-4 py-6 text-center text-foreground-muted">Aún no hay envíos.</td></tr>}</tbody></table></div>

      <div className="card space-y-4">
        <h2 className="font-semibold">📥 Descargar datos para análisis</h2>
        <div className="flex gap-6 flex-wrap text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" checked={anon} onChange={(e) => setAnon(e.target.checked)} /> Anonimizar (códigos S-xxxx en vez de email)</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} /> Solo estudiantes con consentimiento</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={text} onChange={(e) => setText(e.target.checked)} /> Incluir texto de las respuestas</label>
        </div>
        <div className="flex gap-3 flex-wrap">
          <button className="btn-primary text-sm" onClick={() => downloadCsv(`/admin/export/submissions?${qs}&include_text=${text}`, "formulab_dataset_envios.csv")}>Dataset de envíos (1 fila por envío)</button>
          <button className="btn-secondary text-sm" onClick={() => downloadCsv(`/admin/export/students-research?${qs}`, "formulab_dataset_estudiantes.csv")}>Dataset de estudiantes (1 fila por estudiante)</button>
        </div>
        <p className="text-xs text-foreground-muted leading-relaxed">El dataset de envíos incluye: intento, orden diario, hora local y día de la semana, puntaje total y por componente, códigos de error, pistas, tiempo, largo de la respuesta, puntaje previo y delta, minutos desde el intento anterior, aprobación, confianza de la IA, versión del prompt y modelo. Verifica con tu comité de ética el uso de datos de estudiantes y el consentimiento informado.</p>
      </div>
    </div>
  );
}
