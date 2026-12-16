import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { formSections, record, type Field, type Section } from "@/lib/cataloging-profiles/form";
import { getCatalogingProfileVersion } from "@/lib/cataloging-profiles/service";
import { getWorkspace } from "@/lib/workspaces/service";
import { ProfileContent } from "@/components/admin/workspaces/workspaceId/profileContent";

type PageProps = { params: Promise<{ workspaceId: string }> };
const stateLabels: Record<string, string> = { open: "Em edição", published: "Publicado" };

export default function WorkspaceDetailsPage({ params }: PageProps) {
  return <main className="space-y-4 p-4 sm:p-6">
    <Suspense fallback={<p>Carregando catalogação…</p>}>
    <WorkspaceDetails params={params} />
    
    </Suspense>
    <Link href="/admin/workspaces" className="underline">Minhas catalogações</Link>
  </main>;
}

async function WorkspaceDetails({ params }: PageProps) {
  const { workspaceId } = await params;
  const result = await getWorkspace(workspaceId);
  if (result.status === "not_found" || result.status === "forbidden") notFound();
  if (result.status === "unauthenticated") {
    const returnTo = `/admin/workspaces/${encodeURIComponent(workspaceId)}`;
    return <p>Sessão expirada. <a className="underline" href={`/api/auth/login?returnTo=${encodeURIComponent(returnTo)}`}>Entrar novamente</a>.</p>;
  }
  if (result.status !== "ok") return <p>Não foi possível carregar a catalogação. <Link className="underline" href="/admin/workspaces">Voltar para Minhas catalogações</Link>.</p>;

  const workspace = result.data;
  const titleValue = workspace.content.title;
  const titleObject = record(titleValue) ? titleValue : Array.isArray(titleValue) && record(titleValue[0]) ? titleValue[0] : undefined;
  const mainTitle = titleObject?.main_title;
  const title = typeof mainTitle === "string" ? mainTitle
    : Array.isArray(mainTitle) && typeof mainTitle[0] === "string" ? mainTitle[0] : null;
  const binding = workspace.profiles.find(profile => profile.entity_key === "$" && profile.profile_id && profile.profile_version);
  const profileResult = binding ? await getCatalogingProfileVersion(binding.profile_id, binding.profile_version) : null;
  const sections = profileResult?.status === "ok" && formSections(profileResult.data.sections)
    ? profileResult.data.sections : null;
  const state = stateLabels[workspace.state] ?? workspace.state;

  return <section className="space-y-5 rounded-xl border border-default bg-neutral-primary-soft p-5 shadow-sm">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold text-heading">{title || "Sem título"}</h1>
        <div className="flex flex-wrap items-center gap-3 text-sm text-body">
          <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${workspace.state === "published" ? "bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300" : "bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300"}`}>{state}</span>
          <span>Revisão {workspace.revision}</span>
        </div>
      </div>
      {workspace.state === "open" &&
        <Link
          href={`/admin/workspaces/${encodeURIComponent(workspaceId)}/edit`}
          className="inline-flex rounded-lg border border-default-medium bg-neutral-secondary-medium px-4 py-2 text-sm font-medium text-body hover:bg-neutral-tertiary-medium">
          Editar
        </Link>
      }
    </header>
    {!binding ? <p className="text-sm text-body">Perfil bibliográfico não vinculado; conteúdo exibido com identificadores dos campos.</p>
      : !sections ? <p className="text-sm text-body">A definição do perfil {binding.profile_id} versão {binding.profile_version} está indisponível ou inválida. Conteúdo salvo exibido com identificadores dos campos.</p> : null}
    {sections ? 
    <ProfileContent sections={sections} content={workspace.content} /> : 
    <FallbackContent content={workspace.content} />}
   
  </section>;
}

// function ProfileContent({ sections, content }: { sections: Section[]; content: Record<string, unknown> }) {
//   const known = new Set<string>();
//   const rendered = sections.map(section => {
//     const fields = section.fields.flatMap(field => {
//       if (!(field.id in content)) return [];
//       known.add(field.id);
//       return [<FieldValue key={field.id} field={field} value={content[field.id]} />];
//     });
//     return fields.length ? <section key={section.id} className="space-y-3 border-t border-default pt-4"><h2 className="text-lg font-semibold text-heading">{section.label}</h2><div className="grid gap-3 sm:grid-cols-2">{fields}</div></section> : null;
//   });
//   const unknown = Object.fromEntries(Object.entries(content).filter(([key]) => !known.has(key)));
//   const hasKnown = sections.some(section => section.fields.some(field => field.id in content));
//   if (!hasKnown && Object.keys(unknown).length === 0) return <p className="text-sm text-body">Esta revisão ainda não possui metadados preenchidos.</p>;
//   return <>{rendered}{Object.keys(unknown).length > 0 && <section className="space-y-3 border-t border-default pt-4"><h2 className="text-lg font-semibold text-heading">Outros valores salvos</h2><FallbackContent content={unknown} /></section>}</>;
// }

export function FieldValue({ field, value }: { field: Field; value: unknown }) {
  const values = field.max_occurs === null || Array.isArray(value) ? (Array.isArray(value) ? value : [value]) : [value];
  const filled = values.filter(isFilled);
  if (!filled.length) return null;
  return <div className="min-w-0 space-y-2"><h3 className="text-sm font-medium text-heading">{field.ui.label}</h3>{filled.map((item, index) => <div className="rounded-lg bg-neutral-secondary-medium/40 p-3 text-sm text-body" key={index}>
    {field.ui.control === "group" && field.fields ? <GroupValue fields={field.fields} value={item} /> : <Value value={item} />}
  </div>)}</div>;
}

function GroupValue({ fields, value }: { fields: Field[]; value: unknown }) {
  const group = record(value) ? value : {};
  const known = new Set(fields.map(field => field.id));
  const knownValues = fields.flatMap(field => field.id in group && isFilled(group[field.id])
    ? [<FieldValue key={field.id} field={field} value={group[field.id]} />] : []);
  const unknown = Object.fromEntries(Object.entries(group).filter(([key, item]) => !known.has(key) && isFilled(item)));
  return <div className="grid gap-3 sm:grid-cols-2">{knownValues}{Object.keys(unknown).length > 0 && <FallbackContent content={unknown} />}</div>;
}

function isFilled(value: unknown): boolean {
  if (value === null || value === undefined || value === "") return false;
  if (Array.isArray(value)) return value.some(isFilled);
  if (record(value)) return Object.values(value).some(isFilled);
  return true;
}

function Value({ value }: { value: unknown }) {
  if (Array.isArray(value)) return <ul className="list-inside list-disc space-y-1">{value.map((item, index) => <li key={index}><Value value={item} /></li>)}</ul>;
  if (record(value)) {
    const label = value.label ?? value.name ?? value.display_label;
    const reference = value.uri ?? value.id ?? value.reference ?? value.value;
    if (typeof label === "string") return <>{label}{typeof reference === "string" && reference !== label ? <span className="ml-2 break-all text-xs">({reference})</span> : null}</>;
    if (typeof reference === "string") return <span className="break-all">{reference}</span>;
    return <dl className="grid gap-2 sm:grid-cols-2">{Object.entries(value).map(([key, item]) => <div key={key}><dt className="font-medium">{key}</dt><dd className="break-words"><Value value={item} /></dd></div>)}</dl>;
  }
  return <span className="break-words">{typeof value === "string" || typeof value === "number" || typeof value === "boolean" ? String(value) : JSON.stringify(value)}</span>;
}

function FallbackContent({ content }: { content: Record<string, unknown> }) {
  const entries = Object.entries(content).filter(([, value]) => isFilled(value));
  if (!entries.length) return <p className="text-sm text-body">Esta revisão ainda não possui metadados preenchidos.</p>;
  return <dl className="grid gap-3 sm:grid-cols-2">{entries.map(([key, value]) => <div className="space-y-1" key={key}><dt className="text-sm font-medium text-heading">{key}</dt><dd className="rounded-lg bg-neutral-secondary-medium/40 p-3 text-sm text-body"><Value value={value} /></dd></div>)}</dl>;
}
