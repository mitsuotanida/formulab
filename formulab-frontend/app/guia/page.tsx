"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import api from "@/lib/api";
import { patchStoredUser } from "@/lib/auth";
import { useStoredUser } from "@/lib/useUser";
import M from "@/components/ui/Math";
import { clsx } from "clsx";

function Section({ id, n, title, children }: { id: string; n: number; title: string; children: React.ReactNode }) {
  return (
    <section id={id} className="card scroll-mt-6 space-y-4">
      <h2 className="text-lg font-bold flex items-center gap-3">
        <span className="w-8 h-8 rounded-lg bg-primary/20 text-primary flex items-center justify-center text-sm">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

function Tip({ kind = "tip", children }: { kind?: "tip" | "warn" | "ok"; children: React.ReactNode }) {
  const styles = {
    tip: "border-primary/30 bg-primary/5", warn: "border-accent-warn/30 bg-accent-warn/5", ok: "border-accent/30 bg-accent/5",
  };
  const icon = { tip: "💡", warn: "⚠️", ok: "✅" }[kind];
  return <div className={clsx("border rounded-lg px-4 py-3 text-sm leading-relaxed", styles[kind])}>{icon} {children}</div>;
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

function SumExplorer() {
  const [n, setN] = useState(3);
  const terms = Array.from({ length: n }, (_, i) => `c_${i + 1}x_${i + 1}`);
  const shown = n > 4 ? [...terms.slice(0, 3), "\\cdots", `c_${n}x_${n}`] : terms;
  return (
    <div className="bg-surface-2 rounded-lg p-4 space-y-3">
      <p className="text-sm text-foreground-muted">Prueba: ¿cuántos productos <M t="n" /> tiene tu problema?</p>
      <div className="flex gap-2">
        {[2, 3, 4, 6].map((v) => (
          <button key={v} onClick={() => setN(v)} className={clsx("px-3 py-1 rounded-lg border text-sm", n === v ? "bg-primary/20 border-primary text-primary" : "border-border text-foreground-muted")}>n = {v}</button>
        ))}
      </div>
      <M block t={`\\sum_{i=1}^{${n}} c_i\\,x_i \\;=\\; ${shown.join(" + ")}`} />
      <p className="text-xs text-foreground-muted">Lee: “suma, para <em>i</em> desde 1 hasta {n}, de (costo del producto <em>i</em>) por (cantidad del producto <em>i</em>)”.</p>
    </div>
  );
}

const TEMPLATE = `CONJUNTOS E ÍNDICES
i in {1,2,3}: productos

PARÁMETROS
u_i: utilidad por unidad del producto i ($/unidad)
a_ri: consumo del recurso r por unidad de i
b_r: disponibilidad del recurso r

VARIABLES DE DECISIÓN
x_i >= 0: unidades del producto i a producir por semana

FUNCIÓN OBJETIVO
max Z = sum_{i} u_i * x_i

RESTRICCIONES
(R1) Recurso r: sum_{i} a_ri * x_i <= b_r, para todo r
(R2) No negatividad: x_i >= 0

CLASIFICACIÓN
Lineal, porque las variables son continuas y la FO y las restricciones son lineales.`;

export default function GuiaPage() {
  const router = useRouter();
  const user = useStoredUser();
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);

  async function finish() {
    setSaving(true);
    try {
      await api.post("/users/me/guide-complete");
      patchStoredUser({ guide_completed: true });
    } finally {
      router.push("/exercises");
    }
  }

  const toc = [
    ["s0", "¿Qué es formular?"], ["s1", "Los 6 pasos"], ["s2", "Conjuntos e índices"], ["s3", "Parámetros y variables"],
    ["s4", "Variables de decisión"], ["s5", "Sumatorias"], ["s6", "Función objetivo"], ["s7", "Restricciones"],
    ["s8", "Clasificar el modelo"], ["s9", "Ejemplo completo"], ["s10", "Errores típicos"], ["s11", "Cómo escribir tu respuesta"],
  ];

  return (
    <div className="space-y-6 animate-fade-in max-w-4xl">
      <div>
        <p className="text-primary text-sm font-medium">📘 Antes de empezar</p>
        <h1 className="text-3xl font-bold mt-1">Guía: cómo formular un modelo de optimización</h1>
        <p className="text-foreground-muted mt-2">
          Formular es traducir un problema escrito en palabras a matemática. En esta guía (≈ 15 minutos) aprenderás las piezas del modelo:
          índices, sumatorias, variables, función objetivo y restricciones. Después podrás practicar con los ejercicios y recibir retroalimentación de la IA.
        </p>
      </div>

      <nav className="card flex flex-wrap gap-2 sticky top-2 z-10 bg-surface/95 backdrop-blur">
        {toc.map(([id, label], i) => (
          <a key={id} href={`#${id}`} className="text-xs px-3 py-1.5 rounded-full border border-border text-foreground-muted hover:text-primary hover:border-primary/50 transition-colors">{i}. {label}</a>
        ))}
      </nav>

      <Section id="s0" n={0} title="¿Qué es formular un modelo?">
        <p className="text-foreground-muted leading-relaxed">Un problema de optimización busca <strong className="text-foreground">la mejor decisión posible</strong> dentro de lo que está permitido. Para formularlo, responde tres preguntas sobre el enunciado:</p>
        <div className="grid md:grid-cols-3 gap-3">
          {[["🎛️", "¿Qué puedo decidir?", "→ Variables de decisión"], ["🎯", "¿Qué quiero lograr?", "→ Función objetivo (maximizar o minimizar)"], ["🚧", "¿Qué me limita?", "→ Restricciones"]].map(([i, q, a]) => (
            <div key={q} className="bg-surface-2 rounded-lg p-4"><p className="text-2xl">{i}</p><p className="font-semibold mt-1">{q}</p><p className="text-sm text-primary mt-1">{a}</p></div>
          ))}
        </div>
        <Tip>El objetivo de esta plataforma no es resolver el modelo, sino <strong>formularlo bien</strong>. Si la formulación es correcta, un software hace el resto.</Tip>
      </Section>

      <Section id="s1" n={1} title="Los 6 pasos de una buena formulación">
        <ol className="space-y-2 text-sm">
          {[
            ["Lee todo el enunciado", "e identifica qué se decide, qué es dato y qué se quiere optimizar."],
            ["Define conjuntos e índices", "(productos, plantas, meses…) y dales una letra: i, j, t."],
            ["Define los parámetros", "(los datos del enunciado) con un símbolo y su unidad."],
            ["Define las variables de decisión", "con significado, índices, unidades y tipo (continua, entera o binaria)."],
            ["Escribe la función objetivo y las restricciones", "con sumatorias bien indexadas."],
            ["Clasifica el modelo y revisa", "(lineal, entero, binario o mixto) ¿usé todos los datos? ¿las unidades calzan?"],
          ].map(([t, d], i) => (
            <li key={t} className="flex gap-3"><span className="w-6 h-6 shrink-0 rounded-full bg-primary/20 text-primary text-xs flex items-center justify-center">{i + 1}</span><span><strong>{t}</strong> {d}</span></li>
          ))}
        </ol>
      </Section>

      <Section id="s2" n={2} title="Conjuntos e índices (los subíndices)">
        <p className="text-foreground-muted leading-relaxed">Un <strong className="text-foreground">conjunto</strong> agrupa elementos del mismo tipo, y un <strong className="text-foreground">índice</strong> es la letra que recorre ese conjunto. Los subíndices permiten escribir muchas variables o datos con un solo símbolo.</p>
        <M block t="i \in I = \{1,2,3\}\quad(\text{productos}),\qquad r \in R = \{1,2\}\quad(\text{recursos})" />
        <Table head={["En palabras", "En símbolos", "Se lee"]} rows={[
          ["Cantidad producida del producto i", <M key="a" t="x_i" />, "“x sub i”"],
          ["Toneladas enviadas de la planta i al cliente j", <M key="b" t="x_{ij}" />, "“x sub i j”: dos índices"],
          ["Inventario al final del mes t", <M key="c" t="I_t" />, "“I sub t”"],
          ["Consumo del recurso r por unidad del producto i", <M key="d" t="a_{ri}" />, "dato con dos índices"],
        ]} />
        <Tip kind="warn">Cuando una variable tiene dos índices, la cantidad de variables es el producto de los tamaños: 3 plantas × 4 clientes = 12 variables <M t="x_{ij}" />.</Tip>
      </Section>

      <Section id="s3" n={3} title="Parámetros vs. variables">
        <Table head={["", "Parámetro", "Variable de decisión"]} rows={[
          ["¿Quién lo fija?", "El enunciado (es un dato)", "Tú, al decidir (lo calcula el modelo)"],
          ["Ejemplo", <span key="1">utilidad <M t="u_i" />, disponibilidad <M t="b_r" /></span>, <span key="2">unidades a producir <M t="x_i" /></span>],
          ["Regla rápida", "Si me lo dan, es parámetro", "Si puedo cambiarlo yo, es variable"],
        ]} />
        <Tip kind="warn">Error muy frecuente: usar un dato (como 900 kg de harina) como si fuera una variable, o definir como variable algo que el enunciado ya fija.</Tip>
      </Section>

      <Section id="s4" n={4} title="Variables de decisión">
        <p className="text-foreground-muted">Una buena definición responde: <strong className="text-foreground">¿qué mide? ¿de quién? ¿en qué unidad? ¿en qué período?</strong></p>
        <div className="grid md:grid-cols-2 gap-3">
          <Tip kind="ok"><M t="x_i" /> = toneladas del producto <M t="i" /> que se producen por semana, <M t="x_i \ge 0" />.</Tip>
          <Tip kind="warn">“x = producción” ❌ (¿de qué producto? ¿en qué unidad? ¿por semana o por mes?)</Tip>
        </div>
        <Table head={["Tipo", "Cuándo usarla", "Cómo se escribe"]} rows={[
          ["Continua", "Cantidades que pueden dividirse (kg, litros, $, horas)", <M key="a" t="x_i \ge 0" />],
          ["Entera", "Cosas indivisibles que se cuentan (personas, camiones, bobinas)", <M key="b" t="x_i \in \mathbb{Z}^+" />],
          ["Binaria", "Decisiones sí/no (abrir una bodega, elegir un proyecto, asignar A a B)", <M key="c" t="y_j \in \{0,1\}" />],
        ]} />
      </Section>

      <Section id="s5" n={5} title="Sumatorias (Σ) y “para todo” (∀)">
        <p className="text-foreground-muted">La sumatoria es una forma corta de escribir una suma larga. Tiene tres partes: el <strong className="text-foreground">índice</strong> (abajo), el <strong className="text-foreground">límite</strong> (arriba) y el <strong className="text-foreground">término</strong> que se repite.</p>
        <SumExplorer />
        <Table head={["Forma", "Ejemplo", "Significa"]} rows={[
          ["Simple", <M key="1" t="\sum_{i \in I} u_i x_i" />, "recorre todos los productos"],
          ["Doble", <M key="2" t="\sum_{i \in I}\sum_{j \in J} c_{ij}x_{ij}" />, "recorre todas las combinaciones (i, j)"],
          ["Una por cada…", <M key="3" t="\sum_{i} a_{ri}x_i \le b_r \quad \forall r \in R" />, "se repite una restricción por cada recurso r"],
        ]} />
        <Tip>El símbolo <M t="\forall" /> (“para todo”) crea <strong>una restricción distinta por cada valor del índice</strong>. Si omites el “para todo”, no queda claro que son varias restricciones.</Tip>
        <Tip kind="warn">Regla de oro: el índice que suma (<M t="i" />) desaparece al desarrollar la suma; el que NO suma (<M t="r" />) queda “libre” y es el que va con <M t="\forall" />.</Tip>
      </Section>

      <Section id="s6" n={6} title="Función objetivo">
        <p className="text-foreground-muted">Es <strong className="text-foreground">una sola expresión</strong> que mide qué tan buena es una decisión. Se maximiza (utilidad, ingresos, cobertura) o se minimiza (costos, tiempo, desperdicio).</p>
        <M block t="\max Z = \sum_{i \in I} u_i\,x_i \qquad\qquad \min Z = \sum_{j} f_j\,y_j + \sum_{i}\sum_{j} c_{ij}\,x_{ij}" />
        <ul className="text-sm text-foreground-muted space-y-1 list-disc pl-5">
          <li>Todo término debe usar <strong className="text-foreground">variables que ya definiste</strong>.</li>
          <li>Todos los términos deben tener la <strong className="text-foreground">misma unidad</strong> (no sumes pesos con kilos).</li>
          <li>Si hay <strong className="text-foreground">costos fijos</strong> o penalizaciones, son términos de la función objetivo (suelen ir con variables binarias).</li>
        </ul>
      </Section>

      <Section id="s7" n={7} title="Restricciones">
        <p className="text-foreground-muted">Una restricción compara <strong className="text-foreground">lo que usas o produces</strong> (lado izquierdo, con variables) con <strong className="text-foreground">lo que permite el problema</strong> (lado derecho, un dato).</p>
        <M block t="\underbrace{\sum_{i} a_{ri}\,x_i}_{\text{uso del recurso } r}\;\le\;\underbrace{b_r}_{\text{disponibilidad}}" />
        <Table head={["Tipo", "Palabras clave del enunciado", "Forma"]} rows={[
          ["Recurso limitado", "“disponibles”, “a lo más”, “capacidad”", <M key="1" t="\sum_i a_{ri}x_i \le b_r" />],
          ["Mínimo / demanda", "“al menos”, “debe cumplir”, “requerimiento”", <M key="2" t="\sum_i x_{ij} \ge d_j" />],
          ["Igualdad / balance", "“toda la producción”, “exactamente”, inventario", <M key="3" t="I_{t-1}+P_t-D_t=I_t" />],
          ["Enlace (activación)", "costo fijo, “solo si se abre / se prepara”", <M key="4" t="x_i \le K_i\,y_i" />],
          ["Lógica", "“si A entonces B”, “a lo más k”, “excluyentes”", <M key="5" t="y_B \le y_A,\quad \sum_i y_i \le k,\quad y_1+y_2\le 1" />],
          ["Dominio", "siempre", <M key="6" t="x_i\ge 0,\quad y_j\in\{0,1\}" />],
        ]} />
        <Tip kind="warn">Cuidado con el <strong>sentido</strong>: un máximo es “≤”, un mínimo es “≥”. Y no olvides la <strong>no negatividad</strong> y el tipo de cada variable: son parte del modelo.</Tip>
      </Section>

      <Section id="s8" n={8} title="Clasificar el modelo">
        <Table head={["Tipo", "¿Cuándo?"]} rows={[
          [<strong key="a">Lineal (PL)</strong>, "Todas las variables continuas; FO y restricciones lineales."],
          [<strong key="b">Lineal entero (PLE)</strong>, "Todas las variables enteras (personas, unidades indivisibles)."],
          [<strong key="c">Binario (0-1)</strong>, "Todas las variables son 0/1 (asignar, elegir, cubrir)."],
          [<strong key="d">Mixto (PLM)</strong>, "Mezcla variables continuas con enteras/binarias (por ejemplo, abrir una bodega y cuánto despachar)."],
        ]} />
        <Tip>Siempre justifica en una frase: “Mixto, porque hay variables binarias de apertura y variables continuas de flujo”. La clasificación vale puntos en la evaluación.</Tip>
      </Section>

      <Section id="s9" n={9} title="Ejemplo completo resuelto">
        <p className="text-sm text-foreground-muted italic">Una panadería produce pan (utilidad $3.000/docena) y croissants ($6.500/docena). Cada docena de pan usa 1,2 kg de harina y cada docena de croissants 0,9 kg; hay 900 kg de harina. La demanda de pan no supera las 400 docenas. Se pueden producir fracciones de docena.</p>
        <div className="bg-surface-2 rounded-lg p-4 space-y-2 text-sm">
          <p><strong>Variables:</strong> <M t="x_1" /> = docenas de pan por semana; <M t="x_2" /> = docenas de croissants por semana.</p>
          <p><strong>Función objetivo:</strong></p><M block t="\max Z = 3000\,x_1 + 6500\,x_2" />
          <p><strong>Restricciones:</strong></p>
          <M block t="\begin{aligned} 1{,}2\,x_1 + 0{,}9\,x_2 &\le 900 &&\text{(harina)}\\ x_1 &\le 400 &&\text{(demanda de pan)}\\ x_1,\,x_2 &\ge 0 &&\text{(no negatividad)} \end{aligned}" />
          <p><strong>Clasificación:</strong> Lineal, porque las variables son continuas y la función objetivo y las restricciones son lineales.</p>
        </div>
        <Tip kind="ok">Fíjate: cada dato del enunciado aparece en el modelo, cada variable tiene unidad y período, y hay clasificación justificada.</Tip>
      </Section>

      <Section id="s10" n={10} title="Los errores más típicos (y cómo evitarlos)">
        <Table head={["Error", "Cómo evitarlo"]} rows={[
          ["Variables sin descripción ni unidades", "Escribe “x_i = [qué] de [quién] por [período] ([unidad])”."],
          ["Olvidar una restricción del enunciado", "Subraya cada recurso, demanda, límite y condición; tacha cada uno cuando lo modeles."],
          ["Sentido incorrecto (≤ en vez de ≥)", "Máximo/capacidad → ≤; mínimo/requerimiento → ≥."],
          ["Falta de no negatividad o del tipo de variable", "Cierra siempre con la línea de dominio."],
          ["Sumatorias sin índice o sin “para todo”", "Pregúntate: ¿esto es una restricción o una por cada elemento?"],
          ["Multiplicar variables entre sí (x·y)", "Un modelo lineal no multiplica variables; usa restricciones de enlace."],
          ["Clasificar sin justificar", "Una frase que mencione el tipo de variables."],
        ]} />
      </Section>

      <Section id="s11" n={11} title="Cómo escribir tu respuesta en la caja de texto">
        <p className="text-foreground-muted">No necesitas un editor de ecuaciones: escribe en <strong className="text-foreground">texto plano</strong>. La IA entiende ambas notaciones. En cada ejercicio tendrás botones para insertar símbolos (Σ, ≤, ≥, ∈…).</p>
        <Table head={["Para escribir", "Texto plano", "Símbolo"]} rows={[
          ["Subíndice", "x_i, x_ij, x_{ij}", "xᵢ, xᵢⱼ"],
          ["Sumatoria", "sum_{i} u_i*x_i", "Σᵢ uᵢxᵢ"],
          ["Desigualdades", "<=  >=  =", "≤  ≥  ="],
          ["Pertenece / para todo", "in  /  para todo r", "∈  /  ∀r"],
          ["Binaria / entera", "y_j in {0,1};  x_i entero >= 0", "yⱼ ∈ {0,1};  xᵢ ∈ ℤ⁺"],
        ]} />
        <p className="text-sm font-medium">Plantilla recomendada (puedes insertarla en cada ejercicio):</p>
        <pre className="bg-surface-2 border border-border rounded-lg p-4 text-xs font-mono whitespace-pre-wrap overflow-x-auto">{TEMPLATE}</pre>
        <button className="btn-secondary text-sm" onClick={() => { navigator.clipboard?.writeText(TEMPLATE); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
          {copied ? "✓ Copiada" : "📋 Copiar plantilla"}
        </button>
        <Tip kind="warn">Tienes <strong>5 intervenciones por día</strong> con la IA. Antes de enviar, revisa tu respuesta con el checklist de “Cómo jugar”: así cada intento cuenta.</Tip>
      </Section>

      {user?.role === "student" && (
        <div className="card text-center space-y-3 border-accent/30 bg-accent/5">
          <p className="text-2xl">🚀</p>
          <p className="font-semibold">¿Listo para practicar?</p>
          <p className="text-sm text-foreground-muted">Puedes volver a esta guía cuando quieras desde el menú.</p>
          <button onClick={finish} disabled={saving} className="btn-primary">{saving ? "Guardando…" : "Entendido, ¡a practicar!"}</button>
        </div>
      )}
    </div>
  );
}
