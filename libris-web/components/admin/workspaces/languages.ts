"use server";
import { publicApiFetch } from "@/lib/api/client";

// Versão do conjunto de idiomas distribuído com o importador da API.
export async function searchLanguages(q: string) {
  return searchVocabulary("loc-languages", q);
}

export async function searchVocabulary(vocabularyId: string, q: string) {
  const result = await publicApiFetch<{items: {uri: string; label: string}[]}>(`/vocabularies/${encodeURIComponent(vocabularyId)}/concepts`, {
    query: { version: "1.0.0", lang: "pt-BR", q, limit: 20 },
  });
  return result.status === "ok" ? result.data.items : null;
}

export async function resolveLanguage(uri: string) {
  return resolveVocabulary("loc-languages", uri);
}

export async function resolveVocabulary(vocabularyId: string, uri: string) {
  const result = await publicApiFetch<{uri: string; label: string}>(`/vocabularies/${encodeURIComponent(vocabularyId)}/concepts/resolve`, {
    query: { version: "1.0.0", lang: "pt-BR", uri },
  });
  return result.status === "ok" ? result.data : null;
}
