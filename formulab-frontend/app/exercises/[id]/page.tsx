"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";
import { patchStoredUser } from "@/lib/auth";
import { DIFFICULTY_LABELS, DOMAIN_LABELS, TIER_ICONS, type Exercise, type Quota, type Submission } from "@/lib/types";
import { clsx } from "clsx";
import katex from "katex";
import "katex/dist/katex.min.css";

function escapeHtml(text: string) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderLatexToHtml(input: string): string {
  const parts = input.split(/(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$)/g);
  return parts.map((part) => {
    if (part.startsWith("$$") && part.endsWith("$$") && part.length > 4) {
      const math = part.slice(2, -2);
      try {
        return `<div class="katex-display-wrap my-2 overflow-x-auto">${katex.renderToString(math, { displayMode: true, throwOnError: false })}</div>`;
      } catch {
        return `<span class="text-red-400 text-xs font-mono">[Error: ${escapeHtml(math)}]</span>`;
      }
    }
    if (part.startsWith("$") && part.endsWith("$") && part.length > 2) {
      const math = part.slice(1, -1);
      try {
        return katex.renderToString(math, { displayMode: false, throwOnError: false });
      } catch {
        return `<span class="text-red-400 text-xs font-mono">[Error: ${escapeHtml(math)}]</span>`;
      }
    }
    return escapeHtml(part).replace(/\n/g, "<br/>");
  }).join("");
}

const SYMBOLS = ["Σ", "≤", "≥", "=", "∈", "∀", "ℤ⁺", "{0,1}", "x_{ij}", "x_i", "sum_{i}", "max Z =", "min Z ="];

const TEMPLATE = `CONJUNTOS E ÍNDICES
i in {...}: ...

PARÁMETROS
...

VARIABLES DE DECISIÓN
x_i >= 0: ... (unidad, período)

FUNCIÓN OBJETIVO
max Z = ...

RESTRICCIONES
(R1) ...
(R2) No negatividad / dominio: ...

CLASIFICACIÓN DEL MODELO
(lineal / entero / binario / mixto) porque ...`;

function ScoreRing({ score }: { score: number }) {
  const r = 45, circ = 2 * Math.PI * r, offset = circ - (score / 100) * circ;
  const color = score >= 80 ? "#10B981" : score >= 60 ? "#F59E0B" : "#EF4444";
  return (
    <div className="relative flex items-center justify-center w-32 h-32 shrink-0">
      <svg width="128" height="128" className="-rotate-90">
        <circle cx="64" cy="64" r={r} fill="none" stroke="#2A2A3D" strokeWidth="8" />
        <circle cx="64" cy="64" r={r} fill="none" stroke={color} strokeWidth="8" strokeDasharray={circ} strokeDashoffset={offset} strokeLinecap="round" style={{ transition: "stroke-dashoffset 1s ease" }} />
      </svg>
      <div className="absolute text-center"><p className="text-2xl font-bold" style={{ color }}>{score}</p><p className="text-xs text-foreground-muted">/ 100</p></div>
    </div>
  );
}

function DataTable({ headers, rows, caption }: { headers: string[]; rows: string[][]; caption?: string }) {
  return (
    <div className="overflow-x-auto mt-4">
      {caption && <p className="text-xs text-foreground-muted italic mb-1.5">{caption}</p>}
      <table className="w-full text-sm border-collapse">
        <thead><tr>{headers.map((h, i) => <th key={i} className="text-left px-3 py-2 bg-surface-2 border border-border text-foreground-muted font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((row, ri) => <tr key={ri}>{row.map((cell, ci) => <td key={ci} className={clsx("px-3 py-2 border border-border text-xs", ci > 0 && "font-mono")}>{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const SEVERITY = { alta: "text-destructive border-destructive/40 bg-destructive/10", media: "text-accent-warn border-accent-warn/40 bg-accent-warn/10", baja: "text-primary-light border-primary/40 bg-primary/10" } as Record<string, string>;

function apiMessage(err: unknown): string {
  const d = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) return String((d as { message: string }).message);
  return "No se pudo enviar. Intenta nuevamente.";
}

export default function ExercisePage() {
  const { id } = useParams<{ id: string }>();
  const [exercise, setExercise] = useState<Exercise | null>(null);
  const [loadError, setLoadError] = useState("");
  const [content, setContent] = useState("");
  const [submission, setSubmission] = useState<Submission | null>(null);
  const [history, setHistory] = useState<Submission[]>([]);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");
  const [revealedHints, setRevealedHints] = useState<Array<{ order: number; text: string }>>([]);
  const [latexMode, setLatexMode] = useState(false);
  const renderedLatex = useMemo(() => renderLatexToHtml(content), [content]);
  const startRef = useRef(Date.now());
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const areaRef = useRef<HTMLTextAreaElement>(null);

  const loadMeta = () => Promise.all([api.get("/submissions/quota"), api.get(`/submissions/exercise/${id}`)])
    .then(([q, h]) => { setQuota(q.data); setHistory(h.data); }).catch(() => {});

  useEffect(() => {
    api.get(`/exercises/${id}`).then((r) => setExercise(r.data)).catch((e) => setLoadError(apiMessage(e)));
    loadMeta();
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, [id]);

  const noQuota = !!quota && !quota.unlimited && (quota.remaining ?? 0) <= 0;
  const hintsUsed = revealedHints.length;

  async function revealHint(order: number) {
    try {
      const { data } = await api.get(`/exercises/${id}/hints?order=${order}`);
      setRevealedHints((h) => [...h, data]);
    } catch { /* pista inexistente */ }
  }

  function insert(text: string) {
    const el = areaRef.current;
    if (!el) { setContent((c) => c + text); return; }
    const s = el.selectionStart, e = el.selectionEnd;
    const next = content.slice(0, s) + text + content.slice(e);
    setContent(next);
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(s + text.length, s + text.length); });
  }

  async function send() {
    setConfirming(false); setSubmitting(true); setError("");
    const timeSpent = Math.round((Date.now() - startRef.current) / 1000);
    try {
      const { data } = await api.post("/submissions", { exercise_id: id, content, time_spent_sec: timeSpent, hints_used: hintsUsed });
      if (data.quota) setQuota(data.quota);
      const subId = data.submission_id;
      const t0 = Date.now();
      pollRef.current = setInterval(async () => {
        try {
          const { data: sub } = await api.get(`/submissions/${subId}`);
          if (sub.evaluation_status === "complete" || sub.evaluation_status === "error") {
            clearInterval(pollRef.current!);
            setSubmission(sub); setSubmitting(false); startRef.current = Date.now();
            loadMeta();
            if (sub.evaluation_status === "complete") api.get("/users/me").then((r) => patchStoredUser({ xp: r.data.xp, level: r.data.level, streak: r.data.streak })).catch(() => {});
          } else if (Date.now() - t0 > 180000) {
            clearInterval(pollRef.current!); setSubmitting(false);
            setError("La evaluación está tardando más de lo normal. Revisa tu historial en unos minutos.");
          }
        } catch { /* reintenta en el próximo ciclo */ }
      }, 3000);
    } catch (e) {
      setSubmitting(false); setError(apiMessage(e)); loadMeta();
    }
  }

  if (loadError) {
    return (
      <div className="card max-w-xl space-y-3"><p className="text-2xl">🔒</p><p>{loadError}</p>
        <Link href="/exercises" className="btn-secondary inline-block">← Volver a los ejercicios</Link></div>
    );
  }
  if (!exercise) return <div className="flex items-center justify-center h-64 text-foreground-muted animate-pulse">Cargando ejercicio...</div>;

  const fb = submission?.feedback;
  return (
    <div className="space-y-6 animate-fade-in max-w-4xl">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div className="flex-1 min-w-0">
          <Link href="/exercises" className="text-xs text-foreground-muted hover:text-primary">← Ejercicios</Link>
          <div className="flex gap-2 mb-2 mt-2 flex-wrap items-center">
            <span className={`badge-difficulty-${exercise.difficulty}`}>{TIER_ICONS[exercise.difficulty]} {DIFFICULTY_LABELS[exercise.difficulty]}</span>
            <span className="text-xs text-foreground-muted px-2.5 py-1">{DOMAIN_LABELS[exercise.domain]}</span>
            {exercise.topic && <span className="text-xs text-primary-light px-2.5 py-1">{exercise.topic}</span>}
          </div>
          <h1 className="text-xl font-bold">{exercise.order_index && exercise.order_index <= 30 ? `${exercise.order_index}. ` : ""}{exercise.title}</h1>
        </div>
        {quota && !quota.unlimited && (
          <div className={clsx("card py-3 px-4 text-sm text-center", noQuota && "border-destructive/40")}>
            <p className="text-xs text-foreground-muted">Intervenciones hoy</p>
            <p className={clsx("text-xl font-bold font-mono", noQuota ? "text-destructive" : "text-accent")}>{quota.remaining} / {quota.limit}</p>
          </div>
        )}
      </div>

      <div className="card">
        <h2 className="font-semibold mb-3 text-sm uppercase tracking-wider text-foreground-muted">Enunciado</h2>
        {exercise.blocks ? exercise.blocks.map((b, i) => b.type === "p"
          ? <p key={i} className="text-foreground leading-relaxed mb-3 whitespace-pre-line">{b.text}</p>
          : <DataTable key={i} headers={b.headers} rows={b.rows} caption={b.caption} />)
          : <>
            <p className="text-foreground leading-relaxed whitespace-pre-line">{exercise.description}</p>
            {exercise.data_table && <DataTable headers={exercise.data_table.headers} rows={exercise.data_table.rows} />}
          </>}
      </div>

      <div className="card bg-primary/5 border-primary/20">
        <p className="text-sm font-medium text-primary">📋 Se pide</p>
        <p className="mt-2">Formule el modelo de optimización completo: <strong>conjuntos, parámetros, variables de decisión, función objetivo y restricciones</strong>, e indique <strong>de qué tipo es</strong> (lineal, entero, binario o mixto) justificando su clasificación.</p>
      </div>

      {exercise.hints_count > 0 && (
        <div className="card">
          <div className="flex items-center justify-between mb-3 gap-3 flex-wrap">
            <h3 className="text-sm font-semibold text-foreground-muted uppercase tracking-wider">Pistas (no restan XP)</h3>
            <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-accent-warn/10 text-accent-warn border border-accent-warn/20" aria-live="polite">
              💡 Pistas pedidas: {hintsUsed} de {exercise.hints_count}
            </span>
          </div>
          <div className="space-y-3">
            {revealedHints.map((h) => <div key={h.order} className="bg-accent-warn/10 border border-accent-warn/20 rounded-lg px-4 py-3 text-sm"><span className="text-accent-warn font-medium">Pista {h.order}:</span> {h.text}</div>)}
            {[...Array(exercise.hints_count)].map((_, i) => {
              const order = i + 1;
              if (revealedHints.some((h) => h.order === order)) return null;
              return <button key={order} onClick={() => revealHint(order)} className="w-full text-left border border-dashed border-border rounded-lg px-4 py-3 text-sm text-foreground-muted hover:border-accent-warn/50 hover:text-accent-warn transition-all">🔒 Revelar pista {order}</button>;
            })}
          </div>
        </div>
      )}

      <div className="card">
        <div className="flex items-center justify-between mb-3 gap-2 flex-wrap">
          <h3 className="text-sm font-semibold text-foreground-muted uppercase tracking-wider">Tu formulación {history.length > 0 && <span className="normal-case font-normal">· intento {history.filter((h) => h.evaluation_status !== "error").length + 1}</span>}</h3>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1 bg-surface-2 rounded-lg p-1">
              <button onClick={() => setLatexMode(false)} className={clsx("text-xs px-3 py-1 rounded-md font-medium", !latexMode ? "bg-surface text-foreground" : "text-foreground-muted")}>Texto</button>
              <button onClick={() => setLatexMode(true)} className={clsx("text-xs px-3 py-1 rounded-md font-medium", latexMode ? "bg-primary/20 text-primary" : "text-foreground-muted")}>∑ LaTeX</button>
            </div>
            <button onClick={() => { if (!content.trim() || confirm("Esto reemplazará lo que escribiste. ¿Continuar?")) setContent(TEMPLATE); }} className="text-xs text-primary hover:text-primary-light">📄 Insertar plantilla</button>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 mb-2">
          {SYMBOLS.map((s) => <button key={s} type="button" onClick={() => insert(s)} className="px-2.5 py-1 text-xs font-mono rounded border border-border bg-surface-2 hover:border-primary/60 hover:text-primary transition-colors">{s}</button>)}
        </div>
        {latexMode && <p className="text-xs text-foreground-muted mb-2">Usa <code className="bg-surface-2 px-1 rounded text-primary">$...$</code> para matemática en línea y <code className="bg-surface-2 px-1 rounded text-primary">{"$$...$$"}</code> para ecuaciones centradas; abajo ves la vista previa.</p>}
        <div className={clsx("grid gap-3", latexMode ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1")}>
          <textarea ref={areaRef} value={content} onChange={(e) => setContent(e.target.value)} rows={16} disabled={submitting}
            placeholder={"Escribe tu modelo completo en texto plano o con símbolos.\n\nSugerencia: usa la plantilla (conjuntos, parámetros, variables, función objetivo, restricciones y clasificación)."}
            className="input font-mono text-sm resize-y" />
          {latexMode && (
            <div className="bg-surface-2 rounded-xl border border-border p-4 text-sm leading-relaxed min-h-[16rem] overflow-x-auto"
              dangerouslySetInnerHTML={{ __html: content ? renderedLatex : '<span class="text-foreground-muted/50 text-xs italic">La vista previa aparece aquí mientras escribes…</span>' }} />
          )}
        </div>
        <p className="text-xs text-foreground-muted mt-1">{content.length.toLocaleString()} / 12.000 caracteres</p>

        {noQuota ? (
          <div className="mt-4 bg-destructive/10 border border-destructive/30 rounded-lg p-4 text-sm">
            ⏳ Usaste tus {quota?.limit} intervenciones de hoy. Se renuevan a medianoche (hora de Chile). Mientras tanto puedes seguir trabajando tu modelo en la caja o repasar la <Link href="/guia" className="text-primary underline">guía</Link>.
          </div>
        ) : confirming ? (
          <div className="mt-4 border border-primary/40 bg-primary/5 rounded-lg p-4 space-y-3">
            <p className="text-sm">Este envío usará <strong>1 de tus {quota?.remaining ?? "…"} intervenciones restantes de hoy</strong>. ¿Revisaste tu checklist?</p>
            <div className="flex gap-3"><button onClick={send} className="btn-primary">Sí, enviar</button><button onClick={() => setConfirming(false)} className="btn-secondary">Seguir editando</button></div>
          </div>
        ) : (
          <button onClick={() => setConfirming(true)} disabled={submitting || !content.trim()} className="btn-primary mt-4 w-full">
            {submitting ? "⏳ Evaluando con IA…" : "📤 Enviar formulación"}
          </button>
        )}
        {error && <p className="mt-3 text-sm text-destructive">{error}</p>}
      </div>

      {submitting && (
        <div className="card text-center py-8"><div className="animate-spin text-4xl mb-4">⚙️</div>
          <p className="font-medium">La IA está revisando tu formulación…</p><p className="text-foreground-muted text-sm mt-1">Suele tardar entre 10 y 30 segundos. No cierres esta página.</p></div>
      )}

      {submission?.evaluation_status === "complete" && fb && (
        <div className="space-y-4 animate-slide-up">
          <div className="card">
            <div className="flex items-center gap-8 flex-wrap">
              <ScoreRing score={submission.score || 0} />
              <div className="flex-1 min-w-[16rem]">
                <p className="font-semibold text-lg mb-1">Resultado · intento {submission.attempt_number}</p>
                <p className="text-foreground-muted text-sm leading-relaxed">{fb.overall}</p>
                <div className="flex gap-4 mt-3 flex-wrap text-sm">
                  <span className="text-accent font-bold">+{submission.xp_earned} XP</span>
                  {submission.xp_earned === 0 && <span className="text-foreground-muted">(el XP se gana al mejorar tu mejor puntaje)</span>}
                  {submission.hints_used > 0 && <span className="text-foreground-muted">{submission.hints_used} pistas usadas</span>}
                </div>
                {submission.level_up && <p className="mt-2 text-primary font-semibold">🎉 ¡Subiste a nivel {submission.level_up}!</p>}
                {submission.badges_earned.length > 0 && <p className="mt-2 text-accent-warn">🏅 Nueva insignia: {submission.badges_earned.map((b) => b.name).join(", ")}</p>}
              </div>
            </div>
          </div>

          {fb.next_step && <div className="card border-accent/30 bg-accent/5"><p className="text-sm font-medium text-accent">👉 Tu siguiente paso</p><p className="mt-1 text-sm">{fb.next_step}</p></div>}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {([["variables", "Variables de decisión", "🔢"], ["objective", "Función objetivo", "🎯"], ["constraints", "Restricciones", "🔒"], ["classification", "Clasificación del modelo", "🏷️"]] as const).map(([key, label, icon]) => {
              const c = fb[key]; const pct = Math.round((c.score / c.max) * 100);
              return (
                <div key={key} className="card">
                  <div className="flex items-center justify-between mb-2"><p className="text-sm font-medium">{icon} {label}</p>
                    <span className={clsx("text-sm font-bold", pct >= 80 ? "text-accent" : pct >= 50 ? "text-accent-warn" : "text-destructive")}>{c.score}/{c.max}</span></div>
                  <div className="h-1.5 bg-surface-2 rounded-full mb-2"><div className={clsx("h-full rounded-full", pct >= 80 ? "bg-accent" : pct >= 50 ? "bg-accent-warn" : "bg-destructive")} style={{ width: `${pct}%` }} /></div>
                  <p className="text-xs text-foreground-muted leading-relaxed">{c.comment}</p>
                </div>
              );
            })}
          </div>

          {fb.strengths && fb.strengths.length > 0 && (
            <div className="card border-accent/20"><p className="text-sm font-medium text-accent mb-2">✅ Lo que hiciste bien</p>
              <ul className="space-y-1">{fb.strengths.map((s, i) => <li key={i} className="text-sm text-foreground-muted">• {s}</li>)}</ul></div>
          )}

          {fb.priority_fixes && fb.priority_fixes.length > 0 && (
            <div className="card border-primary/20 bg-primary/5"><p className="text-sm font-medium text-primary mb-2">🎯 Corrige primero</p>
              <ol className="space-y-1.5 list-decimal pl-5">{fb.priority_fixes.map((s, i) => <li key={i} className="text-sm">{s}</li>)}</ol></div>
          )}

          {fb.errors && fb.errors.length > 0 && (
            <div className="card"><p className="text-sm font-medium mb-3">🔍 Detalle de lo que hay que corregir</p>
              <div className="space-y-3">{fb.errors.map((e, i) => (
                <div key={i} className="border border-border rounded-lg p-3 text-sm space-y-1">
                  <div className="flex items-center gap-2 flex-wrap"><span className={clsx("text-xs px-2 py-0.5 rounded-full border", SEVERITY[e.severity] || SEVERITY.media)}>{e.severity}</span>
                    <span className="text-xs text-foreground-muted">{e.where}</span></div>
                  <p><strong>Qué pasa:</strong> {e.what}</p>
                  <p className="text-foreground-muted"><strong className="text-foreground">Por qué importa:</strong> {e.why}</p>
                  <p className="text-foreground-muted"><strong className="text-foreground">Cómo pensarlo:</strong> {e.how_to_fix}</p>
                </div>))}</div></div>
          )}

          {fb.hints.length > 0 && (
            <div className="card"><p className="text-sm font-medium mb-2">💡 Sugerencias</p><ul className="space-y-1">{fb.hints.map((h, i) => <li key={i} className="text-sm text-foreground-muted">• {h}</li>)}</ul></div>
          )}

          <button onClick={() => { areaRef.current?.scrollIntoView({ behavior: "smooth", block: "center" }); areaRef.current?.focus(); }} className="btn-secondary w-full">✏️ Mejorar mi respuesta</button>
        </div>
      )}

      {submission?.evaluation_status === "error" && (
        <div className="card border-destructive/30 bg-destructive/10"><p className="text-destructive text-sm">{submission.feedback?.overall || "Hubo un error al evaluar. Intenta nuevamente."}</p></div>
      )}

      {history.filter((h) => h.evaluation_status === "complete").length > 0 && (
        <div className="card"><h3 className="text-sm font-semibold mb-3 text-foreground-muted uppercase tracking-wider">Mis intentos en este ejercicio</h3>
          <div className="flex gap-2 flex-wrap">{[...history].reverse().filter((h) => h.evaluation_status === "complete").map((h) => (
            <div key={h.id} className="bg-surface-2 rounded-lg px-3 py-2 text-xs text-center"><p className="text-foreground-muted">#{h.attempt_number}</p>
              <p className={clsx("font-bold text-base", (h.score ?? 0) >= 70 ? "text-accent" : "text-accent-warn")}>{h.score}</p></div>))}</div></div>
      )}
    </div>
  );
}
