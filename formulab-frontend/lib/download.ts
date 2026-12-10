import api from "@/lib/api";

export async function downloadCsv(endpoint: string, filename: string) {
  const r = await api.get(endpoint, { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([r.data], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
