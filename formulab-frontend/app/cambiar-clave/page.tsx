"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import api from "@/lib/api";
import { patchStoredUser, clearSession } from "@/lib/auth";
import { useStoredUser } from "@/lib/useUser";

export default function ChangePasswordPage() {
  const router = useRouter();
  const user = useStoredUser();
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const forced = !!user?.must_change_password;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (form.next.length < 8) { setError("La nueva contraseña debe tener al menos 8 caracteres"); return; }
    if (form.next !== form.confirm) { setError("Las contraseñas nuevas no coinciden"); return; }
    setLoading(true);
    try {
      await api.post("/auth/change-password", { current_password: form.current, new_password: form.next });
      patchStoredUser({ must_change_password: false });
      router.replace(user?.role === "student" && !user?.guide_completed ? "/guia" : "/dashboard");
    } catch (err: unknown) {
      const d = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      setError(typeof d === "string" ? d : "No se pudo cambiar la contraseña");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-background px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary/20 border border-primary/30 mb-4"><span className="text-3xl">🔐</span></div>
          <h1 className="text-2xl font-bold">{forced ? "Elige tu contraseña" : "Cambiar contraseña"}</h1>
          {forced && <p className="text-foreground-muted mt-2 text-sm">Ingresaste con una contraseña provisoria. Por seguridad, define una nueva para continuar.</p>}
        </div>
        <div className="card">
          {error && <div className="bg-destructive/10 border border-destructive/30 text-destructive text-sm rounded-lg p-3 mb-4">{error}</div>}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="text-sm text-foreground-muted mb-1.5 block">{forced ? "Contraseña provisoria" : "Contraseña actual"}</label>
              <input type="password" value={form.current} onChange={(e) => setForm({ ...form, current: e.target.value })} required className="input" autoComplete="current-password" />
              {forced && <p className="text-xs text-foreground-muted mt-1">Es tu RUT completo, sin puntos ni guion (por ejemplo 123456785).</p>}
            </div>
            <div>
              <label className="text-sm text-foreground-muted mb-1.5 block">Nueva contraseña (mínimo 8 caracteres)</label>
              <input type="password" value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })} required minLength={8} className="input" autoComplete="new-password" />
            </div>
            <div>
              <label className="text-sm text-foreground-muted mb-1.5 block">Repite la nueva contraseña</label>
              <input type="password" value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} required className="input" autoComplete="new-password" />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full">{loading ? "Guardando…" : "Guardar contraseña"}</button>
          </form>
          {forced && (
            <button onClick={() => { clearSession(); router.replace("/login"); }} className="w-full text-center text-xs text-foreground-muted hover:text-foreground mt-4">Cerrar sesión</button>
          )}
        </div>
      </div>
    </div>
  );
}
