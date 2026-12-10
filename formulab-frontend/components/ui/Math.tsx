"use client";
import katex from "katex";

/** Fórmula LaTeX renderizada con KaTeX. `block` la centra en su propia línea. */
export default function M({ t, block = false }: { t: string; block?: boolean }) {
  const html = katex.renderToString(t, { throwOnError: false, displayMode: block, strict: "ignore" });
  if (block) return <div className="my-3 overflow-x-auto text-center" dangerouslySetInnerHTML={{ __html: html }} />;
  return <span dangerouslySetInnerHTML={{ __html: html }} />;
}
