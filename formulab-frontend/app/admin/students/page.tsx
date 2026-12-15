"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import api from "@/lib/api";
import { downloadCsv } from "@/lib/download";
import { LEVEL_NAMES } from "@/lib/types";
import { clsx } from "clsx";

interface Row {
  id: string; student_code: string; name: string; email: string; xp: number; level: number; streak: number;
  research_consent: boolean; guide_completed: boolean; last_activity: string | null;
  n_submissions: number; n_exercises_attempted: number; n_exercises_passed: number;
  avg_score: number | null; avg_first_attempt_score: number | null; avg_attempts_to_pass: number | null;
  avg_improvement: number | null; avg_time_sec: number | null; total_hints_used: number; active_days: number;
  days_hit_daily_limit: number; top_errors: { code: string; label: string; count: number }[];
}

const fmt = (v: number | null | undefined, d = 0) => (v == null ? "—" : v.toFixed(d));
const scoreColor = (v: number | null) => (v == null ? "" : v >= 70 ? "text-accent" : v >= 50 ? "text-accent-warn" : "text-destructive");

export default function AdminStudentsPage() {
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [reset, setReset] = useState<{ name: string; email: string; temp: string } | null>(null);

  async function resetPassword(s: Row) {
    if (!confirm(`¿Restablecer la contraseña de ${s.name}? Se generará una clave provisoria y deberá cambiarla al ingresar.`)) return;
    try {
      const { data } = await api.post(`/admin/students/${s.id}/reset-password`, {});
      setReset({ name: s.name, email: s.email, temp: data.temporary_password });
    } catch { alert("No se pudo restablecer la contraseña"); }
  }

  useEffect(() => { api.get("/admin/students/overview").then((r) => setRows(r.data)).finally(() => setLoading(false)); }, []);
  const filtered = rows.filter((r) => (r.name + r.email).toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-2xl font-bold">👥 Desempeño de estudiantes</h1>
          <p className="text-foreground-muted text-sm mt-1">{rows.length} estudiantes · {rows.filter((r) => r.n_submissions > 0).length} con actividad</p>
        </div>
        <div className="flex gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar…" className="input !py-2 w-48" />
          <button className="btn-secondary text-sm" onClick={() => downloadCsv("/admin/export/students-research?anonymize=false&consent_only=false", "estudiantes.csv")}>📥 CSV</button>
        </div>
      </div>

      <div className="card p-0 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border">
              {["Estudiante", "Envíos", "Prom.", "1er intento", "Aprobados", "Intentos p/aprobar", "Mejora", "Días activos", "Pistas", "Errores más comunes", ""].map((h) => (
                <th key={h} className="text-left px-4 py-3 text-foreground-muted font-medium text-xs uppercase tracking-wider whitespace-nowrap">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? [...Array(5)].map((_, i) => <tr key={i} className="border-b border-border">{[...Array(11)].map((_, j) => <td key={j} className="px-4 py-3"><div className="h-4 bg-surface-2 rounded animate-pulse" /></td>)}</tr>)
              : filtered.map((s) => (
                <tr key={s.id} className="border-b border-border last:border-0 hover:bg-surface-2 transition-colors">
                  <td className="px-4 py-3"><p className="font-medium">{s.name}</p><p className="text-xs text-foreground-muted">{LEVEL_NAMES[s.level]} · {s.xp.toLocaleString()} XP · 🔥{s.streak}{!s.guide_completed && " · sin guía"}</p></td>
                  <td className="px-4 py-3 font-mono">{s.n_submissions}</td>
                  <td className={clsx("px-4 py-3 font-mono font-semibold", scoreColor(s.avg_score))}>{fmt(s.avg_score)}</td>
                  <td className={clsx("px-4 py-3 font-mono", scoreColor(s.avg_first_attempt_score))}>{fmt(s.avg_first_attempt_score)}</td>
                  <td className="px-4 py-3 font-mono">{s.n_exercises_passed}/{s.n_exercises_attempted}</td>
                  <td className="px-4 py-3 font-mono">{fmt(s.avg_attempts_to_pass, 1)}</td>
                  <td className="px-4 py-3 font-mono">{s.avg_improvement == null ? "—" : `+${fmt(s.avg_improvement)}`}</td>
                  <td className="px-4 py-3 font-mono">{s.active_days}{s.days_hit_daily_limit > 0 && <span title="Días que llegó al límite diario" className="text-accent-warn"> ⏳{s.days_hit_daily_limit}</span>}</td>
                  <td className="px-4 py-3 font-mono">{s.total_hints_used}</td>
                  <td className="px-4 py-3 text-xs text-foreground-muted">{s.top_errors.map((e) => e.code).join(", ") || "—"}</td>
                  <td className="px-4 py-3 whitespace-nowrap"><Link href={`/admin/students/${s.id}`} className="text-primary text-xs hover:text-primary-light">Ver detalle →</Link><button onClick={() => resetPassword(s)} className="ml-3 text-xs text-accent-warn hover:underline">Restablecer clave</button></td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {reset && (
        <div className="card border-accent-warn/40 space-y-2">
          <p className="font-semibold">Clave provisoria de {reset.name}</p>
          <p className="text-sm text-foreground-muted">{reset.email}</p>
          <p className="text-2xl font-mono bg-surface-2 rounded-lg px-4 py-2 inline-block select-all">{reset.temp}</p>
          <p className="text-xs text-foreground-muted">Se muestra solo ahora. Entrégasela al estudiante: deberá cambiarla en su próximo ingreso.</p>
          <button onClick={() => setReset(null)} className="btn-secondary text-sm">Listo, ya la copié</button>
        </div>
      )}

      <p className="text-xs text-foreground-muted">“Mejora” = diferencia promedio entre el mejor puntaje y el primer intento en ejercicios con 2+ envíos. ⏳ = días en que llegó al límite diario de intervenciones.</p>
    </div>
  );
}
