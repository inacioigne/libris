"use server";
import { publicApiFetch } from "@/lib/api/client";

// Versão do conjunto de idiomas distribuído com o importador da API.
export async function searchLanguages(q: string) {
  const result = await publicApiFetch<{items: {uri: string; label: string}[]}>("/vocabularies/loc-languages/concepts", {
    query: { version: "1.0.0", lang: "pt-BR", q, limit: 20 },
  });
  return result.status === "ok" ? result.data.items : null;
}
