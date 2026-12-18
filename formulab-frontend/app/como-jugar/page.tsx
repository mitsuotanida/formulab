"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import api from "@/lib/api";
import { useStoredUser } from "@/lib/useUser";
import type { Quota } from "@/lib/types";

function Card({ title, icon, children }: { title: string; icon: string; children: React.ReactNode }) {
  return (
    <section className="card space-y-4">
      <h2 className="text-lg font-bold flex items-center gap-3"><span className="text-2xl">{icon}</span>{title}</h2>
      {children}
    </section>
  );
}

function Table({ head, rows }: { head: string[]; rows: React.ReactNode[][] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm border-collapse">
        <thead><tr>{head.map((h) => <th key={h} className="text-left px-3 py-2 bg-surface-2 border border-border text-foreground-muted font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="px-3 py-2 border border-border align-top">{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const CHECKLIST = [
  "Definí TODAS las variables: qué miden, de quién, en qué unidad y por qué período.",
  "Indiqué el tipo de cada variable (continua, entera o binaria) y lo justifiqué con el enunciado.",
  "La función objetivo dice max o min, usa solo variables definidas y todos sus términos (¡incluidos costos fijos!).",
  "Hay una restricción por cada recurso, demanda, límite o condición del enunciado (los taché uno a uno).",
  "Revisé el sentido de cada desigualdad: máximo → ≤, mínimo → ≥, “exactamente / toda” → =.",
  "Usé sumatorias con índice y escribí “para todo” donde corresponde.",
  "Agregué no negatividad y el dominio (entera/binaria) de las variables.",
  "Las unidades de cada restricción y de la función objetivo son consistentes.",
  "Clasifiqué el modelo (lineal, entero, binario o mixto) y escribí una frase que lo justifique.",
  "Releí el enunciado una última vez buscando algún dato que no haya usado.",
];

export default function ComoJugarPage() {
  const user = useStoredUser();
  const [quota, setQuota] = useState<Quota | null>(null);
  useEffect(() => { api.get("/submissions/quota").then((r) => setQuota(r.data)).catch(() => {}); }, []);

  return (
    <div className="space-y-6 animate-fade-in max-w-4xl">
      <div>
        <p className="text-primary text-sm font-medium">🎮 Reglas del juego</p>
        <h1 className="text-3xl font-bold mt-1">Cómo obtener el máximo puntaje</h1>
        <p className="text-foreground-muted mt-2">
          En FormuLab practicas formulando modelos y la IA te da retroalimentación inmediata. Tu meta en cada ejercicio es llegar a <strong className="text-foreground">100 puntos</strong>;
          cada punto se convierte en experiencia (XP) que sube tu nivel y desbloquea ejercicios más difíciles.
        </p>
        {quota && !quota.unlimited && (
          <p className="mt-3 text-sm bg-primary/10 border border-primary/30 rounded-lg px-4 py-2 inline-block">
            Hoy te quedan <strong>{quota.remaining}</strong> de {quota.limit} intervenciones.
          </p>
        )}
      </div>

      <Card title="Cómo funciona una ronda" icon="🔁">
        <ol className="space-y-2 text-sm">
          {[
            "Elige un ejercicio de tu nivel y lee el enunciado completo (¡y las tablas!).",
            "Escribe tu formulación en la caja de texto: variables, función objetivo, restricciones y clasificación del modelo.",
            "Revisa tu checklist y presiona Enviar. La IA te corrige en menos de un minuto.",
            "Lee la retroalimentación: qué hiciste bien, qué corregir primero y el siguiente paso.",
            "Mejora tu respuesta y vuelve a enviar. Solo te dan XP los puntos que MEJORAS respecto de tu mejor intento.",
          ].map((t, i) => (
            <li key={i} className="flex gap-3"><span className="w-6 h-6 shrink-0 rounded-full bg-primary/20 text-primary text-xs flex items-center justify-center">{i + 1}</span>{t}</li>
          ))}
        </ol>
      </Card>

      <Card title="Los 100 puntos de cada ejercicio" icon="🎯">
        <Table head={["Componente", "Puntos", "Qué evalúa la IA", "Cómo conseguir el máximo"]} rows={[
          [<strong key="1">Variables de decisión</strong>, "25", "Que estén todas, bien definidas (significado, índices, unidades) y con el tipo correcto.", "Una definición por familia de variables: “x_i = toneladas del producto i por semana, x_i ≥ 0”."],
          [<strong key="2">Función objetivo</strong>, "25", "Sentido (max/min), todos los términos y coeficientes, uso correcto de las variables.", "Revisa que cada costo o utilidad del enunciado aparezca, incluidos costos fijos y penalizaciones."],
          [<strong key="3">Restricciones</strong>, "40", "Que estén todas, con el sentido correcto, coeficientes y lados derechos correctos, y no negatividad.", "Tacha del enunciado cada límite, demanda y condición a medida que la modelas. Es lo que más puntos vale."],
          [<strong key="4">Clasificación</strong>, "10", "Tipo de modelo correcto (lineal, entero, binario o mixto) y justificado.", "Escribe el tipo y una frase: “mixto, porque hay binarias y continuas”."],
        ]} />
        <p className="text-sm text-foreground-muted">La evaluación acepta <strong className="text-foreground">formulaciones equivalentes</strong>: otra notación, otro orden o variables distintas valen igual si el modelo es correcto. Se puntúa el <em>significado</em>, no el formato.</p>
      </Card>

      <Card title="Cómo se calcula el XP" icon="⭐">
        <p className="text-sm text-foreground-muted">Cada envío entrega XP solo por lo que <strong className="text-foreground">mejoras</strong>. Repetir un puntaje que ya lograste no suma (así se premia aprender, no insistir).</p>
        <Table head={["Nivel del ejercicio", "XP por puntaje", "Bonus perfecto (100 pts)", "XP máximo por ejercicio"]} rows={[
          [<span key="1">🌱 Básico</span>, "50 × (mejora / 100)", "+50", <strong key="a" className="text-accent">100 XP</strong>],
          [<span key="2">🔥 Intermedio</span>, "100 × (mejora / 100)", "+50", <strong key="b" className="text-accent">150 XP</strong>],
          [<span key="3">🏔️ Avanzado</span>, "200 × (mejora / 100)", "+50", <strong key="c" className="text-accent">250 XP</strong>],
        ]} />
        <Table head={["Bonus / descuento", "Regla"]} rows={[
          ["🎬 Primer envío", "+25 XP, una única vez."],
          ["🔥 Racha", "+10 XP por cada día seguido practicando (hasta +50), una vez al día, en tu primer envío del día."],
          ["💡 Pistas", "Pedir pistas no te quita XP. Solo se lleva la cuenta de cuántas has usado en cada ejercicio."],
          ["🏆 Perfecto", "+50 XP la primera vez que llegas a 100 puntos en un ejercicio."],
        ]} />
        <p className="text-sm text-foreground-muted">Ejemplo: en un ejercicio Básico sacas 60 y luego 100. Primer envío: 50 × 60/100 = 30 XP. Segundo: 50 × 40/100 = 20 XP + 50 de bonus perfecto.</p>
      </Card>

      <Card title="Máximo 5 intervenciones por día" icon="⏳">
        <p className="text-sm text-foreground-muted leading-relaxed">
          Cada vez que envías una formulación a la IA usas <strong className="text-foreground">1 de tus 5 intervenciones diarias</strong> (se renuevan cada día a medianoche, hora de Chile). Si la IA falla por un problema técnico, ese envío <strong className="text-foreground">no se descuenta</strong>.
        </p>
        <div className="grid md:grid-cols-2 gap-3 text-sm">
          <div className="bg-surface-2 rounded-lg p-4"><p className="font-semibold mb-1">Estrategia para aprovecharlas</p>
            <ul className="space-y-1 text-foreground-muted list-disc pl-4">
              <li>Primero piensa y escribe un borrador en papel; envía cuando cumplas tu checklist.</li>
              <li>No gastes envíos “para ver qué dice”: cada uno debe incluir una mejora.</li>
              <li>Entre un envío y otro, corrige solo lo prioritario que te indicó la IA.</li>
            </ul></div>
          <div className="bg-surface-2 rounded-lg p-4"><p className="font-semibold mb-1">Dónde ves cuántas te quedan</p>
            <p className="text-foreground-muted">En la parte superior de cada ejercicio y en tu dashboard. Antes de enviar se te pedirá confirmar.</p></div>
        </div>
      </Card>

      <Card title="Niveles de dificultad y desbloqueo" icon="🧗">
        <Table head={["Nivel", "Cómo se desbloquea", "Qué practicas"]} rows={[
          ["🌱 Básico", "Disponible desde el inicio", "Mezclas, dieta, transporte, asignación, mochila, turnos."],
          ["🔥 Intermedio", "Aprobar (≥ 70 pts) 5 ejercicios Básicos", "Multiperíodo, costos fijos, lógica binaria, redes, minimax, metas."],
          ["🏔️ Avanzado", "Aprobar (≥ 70 pts) 6 ejercicios Intermedios", "Ruteo, secuenciación, lotificación, descuentos por tramos, redes de dos niveles."],
        ]} />
        <p className="text-sm text-foreground-muted">Un ejercicio cuenta como “aprobado” cuando tu mejor puntaje es 70 o más. Puedes seguir mejorándolo después.</p>
      </Card>

      <Card title="Niveles de jugador, rachas e insignias" icon="🏅">
        <Table head={["Jugador", "XP necesario"]} rows={[["Intern", "0"], ["Junior", "500"], ["Engineer", "1.500"], ["Senior", "3.500"], ["Staff", "7.500"], ["Principal", "15.000"]]} />
        <p className="text-sm text-foreground-muted">Insignias: <em>First Blood</em> (primer envío), <em>3-Day Streak / Week Warrior / Iron Coder</em> (rachas de 3, 7 y 30 días), <em>Rising Star</em> y <em>Engineer Badge</em> (hitos de XP), <em>Perfectionist</em> (3 formulaciones perfectas), <em>Hard Mode</em> (5 ejercicios difíciles aprobados) y las de dominio por tipo de modelo.</p>
      </Card>

      <Card title="Checklist antes de enviar (la receta del 100)" icon="✅">
        <ul className="space-y-2 text-sm">
          {CHECKLIST.map((c, i) => (
            <li key={i} className="flex gap-3"><span className="text-accent">☐</span><span>{c}</span></li>
          ))}
        </ul>
      </Card>

      <div className="flex gap-3">
        <Link href="/guia" className="btn-secondary">📘 Ver la guía de formulación</Link>
        {user && <Link href="/exercises" className="btn-primary">📐 Ir a los ejercicios</Link>}
      </div>
    </div>
  );
}
