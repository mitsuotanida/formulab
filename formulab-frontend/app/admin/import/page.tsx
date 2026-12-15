"use client";
import { useState } from "react";
import api from "@/lib/api";
import { clsx } from "clsx";

interface Result {
  dry_run: boolean; total_rows: number; created: number;
  skipped_existing: { row: number; email: string }[];
  invalid: { row: number; email: string; reason: string }[];
}

const EXAMPLE = `correo;rut;nombre;apellidos
ana.perez@mail.udp.cl;12.345.678-5;Ana;Pérez Soto
beto.rojas@mail.udp.cl;9.876.543-3;Beto;Rojas Díaz`;

export default function ImportRosterPage() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function send(dryRun: boolean) {
    if (!file) return;
    setLoading(true); setError("");
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await api.post(`/admin/students/import?dry_run=${dryRun}`, fd, { headers: { "Content-Type": "multipart/form-data" } });
      setResult(data);
    } catch (e: unknown) {
      const d = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      setError(typeof d === "string" ? d : "No se pudo procesar el archivo");
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6 animate-fade-in max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold">📥 Importar nómina de estudiantes</h1>
        <p className="text-foreground-muted text-sm mt-1">Crea las cuentas desde un archivo CSV. Cada estudiante entra con su correo y una clave provisoria que debe cambiar en el primer ingreso.</p>
      </div>

      <div className="card space-y-3 text-sm">
        <p className="font-medium">Cómo funciona</p>
        <ul className="list-disc pl-5 space-y-1 text-foreground-muted">
          <li>Columnas obligatorias: <code className="text-primary">correo</code> (o <code className="text-primary">email</code>) y <code className="text-primary">rut</code>. Opcionales: <code className="text-primary">nombre</code> y <code className="text-primary">apellidos</code>. Separador coma, punto y coma o tabulación.</li>
          <li><strong className="text-foreground">Clave provisoria = RUT completo sin puntos ni guion</strong> (p. ej. 123456785). Se valida el dígito verificador.</li>
          <li><strong className="text-foreground">El RUT no se guarda</strong> en la base de datos: solo se usa para generar la clave en este momento.</li>
          <li>Los correos que ya existen se omiten (no se les cambia la clave). Máximo 120 estudiantes por archivo.</li>
          <li>Si un estudiante olvida su clave, la restableces desde la lista de estudiantes.</li>
        </ul>
        <pre className="bg-surface-2 border border-border rounded-lg p-3 text-xs font-mono overflow-x-auto">{EXAMPLE}</pre>
      </div>

      <div className="card space-y-4">
        <input type="file" accept=".csv,.txt,text/csv" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); }} className="text-sm" />
        <div className="flex gap-3 flex-wrap">
          <button disabled={!file || loading} onClick={() => send(true)} className="btn-secondary">🔍 Revisar sin crear</button>
          <button disabled={!file || loading} onClick={() => send(false)} className="btn-primary">{loading ? "Procesando…" : "Crear cuentas"}</button>
        </div>
        {error && <p className="text-sm text-destructive">{error}</p>}
      </div>

      {result && (
        <div className="card space-y-4">
          <p className={clsx("font-semibold", result.dry_run ? "text-primary" : "text-accent")}>
            {result.dry_run ? "Vista previa (no se creó nada)" : "Importación terminada"}
          </p>
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="bg-surface-2 rounded-lg p-3"><p className="text-2xl font-bold text-accent">{result.created}</p><p className="text-xs text-foreground-muted">{result.dry_run ? "se crearían" : "creadas"}</p></div>
            <div className="bg-surface-2 rounded-lg p-3"><p className="text-2xl font-bold text-accent-warn">{result.skipped_existing.length}</p><p className="text-xs text-foreground-muted">ya existían</p></div>
            <div className="bg-surface-2 rounded-lg p-3"><p className="text-2xl font-bold text-destructive">{result.invalid.length}</p><p className="text-xs text-foreground-muted">con errores</p></div>
          </div>
          {result.invalid.length > 0 && (
            <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left text-xs text-foreground-muted uppercase"><th className="py-2 pr-3">Fila</th><th className="pr-3">Correo</th><th>Problema</th></tr></thead>
              <tbody>{result.invalid.map((r, i) => <tr key={i} className="border-t border-border"><td className="py-2 pr-3 font-mono">{r.row}</td><td className="pr-3">{r.email || "—"}</td><td className="text-destructive">{r.reason}</td></tr>)}</tbody></table></div>
          )}
          {result.skipped_existing.length > 0 && <p className="text-xs text-foreground-muted">Omitidos por existir: {result.skipped_existing.map((s) => s.email).join(", ")}</p>}
        </div>
      )}
    </div>
  );
}
