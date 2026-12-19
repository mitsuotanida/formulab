"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";
import { getStoredUser } from "@/lib/auth";
import { DOMAIN_LABELS, TIER_ICONS, type Exercise, type Quota, type TierStatus } from "@/lib/types";
import { clsx } from "clsx";

const TIER_TEXT: Record<string, string> = {
  easy: "Estructuras clásicas: mezcla, dieta, transporte, asignación, mochila y turnos.",
  medium: "Multiperíodo, costos fijos, lógica binaria, redes, minimax y metas.",
  hard: "Ruteo, secuenciación, lotificación, descuentos por tramos y redes en dos niveles.",
};

export default function ExercisesPage() {
  const router = useRouter();
  const user = getStoredUser();
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [tiers, setTiers] = useState<TierStatus[]>([]);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true); setError(null);
    Promise.all([api.get("/exercises?per_page=100"), api.get("/exercises/progress"), api.get("/submissions/quota")])
      .then(([e, p, q]) => { setExercises(e.data.data); setTiers(p.data.tiers); setQuota(q.data); })
      .catch((e) => {
        const status = e?.response?.status; const detail = e?.response?.data?.detail;
        const msg = typeof detail === "string" ? detail : e?.message || "Error desconocido";
        setError(status ? `Error ${status}: ${msg}` : msg);
      })
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (user?.role === "student" && !user.guide_completed) { router.replace("/guia"); return; }
    load();
  }, []);

  return (
    <div className="space-y-8 animate-fade-in">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-2xl font-bold">Ejercicios</h1>
          <p className="text-foreground-muted text-sm mt-1">Un camino escalado: aprueba (≥ 70 pts) ejercicios de un nivel para desbloquear el siguiente.</p>
        </div>
        {quota && !quota.unlimited && (
          <div className="card py-3 px-4 text-sm">
            <span className="text-foreground-muted">Intervenciones de hoy: </span>
            <strong className={quota.remaining === 0 ? "text-destructive" : "text-accent"}>{quota.remaining} / {quota.limit}</strong>
          </div>
        )}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">{[...Array(6)].map((_, i) => <div key={i} className="card h-36 animate-pulse bg-surface-2" />)}</div>
      ) : error ? (
        <div className="card max-w-xl space-y-3">
          <p className="font-semibold">No se pudieron cargar los ejercicios</p>
          <p className="text-sm text-accent-warn font-mono break-words">{error}</p>
          <button className="btn-primary text-sm" onClick={load}>Reintentar</button>
        </div>
      ) : tiers.map((tier) => {
        const list = exercises.filter((e) => e.difficulty === tier.key);
        const path = list.filter((e) => (e.order_index ?? 0) <= 30 && (e.order_index ?? 0) > 0);
        const bank = list.filter((e) => !((e.order_index ?? 0) <= 30 && (e.order_index ?? 0) > 0));
        const locked = !tier.unlocked;
        const Card = ({ ex }: { ex: Exercise }) => {
          const inner = (
            <div className={clsx("card space-y-3 h-full", locked ? "opacity-50" : "card-hover")}>
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1">
                  {ex.order_index && ex.order_index <= 30 ? <p className="text-xs text-foreground-muted mb-1">Ejercicio {ex.order_index}</p> : null}
                  <h3 className="font-medium text-sm line-clamp-2">{ex.title}</h3>
                </div>
                {locked ? <span>🔒</span> : ex.user_best_score != null && (
                  <div className={clsx("text-xs font-bold shrink-0 rounded-full w-9 h-9 flex items-center justify-center",
                    ex.user_best_score >= 70 ? "bg-accent/20 text-accent" : "bg-accent-warn/20 text-accent-warn")}>{ex.user_best_score}</div>
                )}
              </div>
              {ex.topic && <p className="text-xs text-primary-light">{ex.topic}</p>}
              <div className="flex items-center justify-between text-xs text-foreground-muted">
                <span>{DOMAIN_LABELS[ex.domain]}</span>
                <span>{ex.hints_count} pistas · {ex.user_attempts} intentos</span>
              </div>
            </div>
          );
          return locked ? <div>{inner}</div> : <Link href={`/exercises/${ex.id}`} className="block">{inner}</Link>;
        };
        return (
          <section key={tier.key} className="space-y-4">
            <div className="flex items-center justify-between gap-4 flex-wrap">
              <div>
                <h2 className="text-xl font-bold flex items-center gap-2">{TIER_ICONS[tier.key]} Nivel {tier.label} {locked && <span className="text-sm font-normal text-foreground-muted">🔒 bloqueado</span>}</h2>
                <p className="text-sm text-foreground-muted">{TIER_TEXT[tier.key]}</p>
              </div>
              <div className="text-right text-xs text-foreground-muted">
                <p>Aprobados en este nivel: <strong className="text-foreground">{tier.passed} / {tier.total}</strong></p>
                {locked && tier.requires_tier_label && (
                  <p className="text-accent-warn mt-1">Para abrirlo: aprueba {tier.required_passed} del nivel {tier.requires_tier_label} ({tier.current_passed}/{tier.required_passed})</p>
                )}
              </div>
            </div>
            <div className="h-1.5 bg-surface-2 rounded-full overflow-hidden"><div className="h-full bg-primary rounded-full" style={{ width: `${tier.total ? (tier.passed / tier.total) * 100 : 0}%` }} /></div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">{path.map((ex) => <Card key={ex.id} ex={ex} />)}</div>
            {bank.length > 0 && (
              <details className="group">
                <summary className="text-sm text-foreground-muted cursor-pointer hover:text-foreground">Banco complementario del curso ({bank.length})</summary>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-4">{bank.map((ex) => <Card key={ex.id} ex={ex} />)}</div>
              </details>
            )}
          </section>
        );
      })}
    </div>
  );
}
