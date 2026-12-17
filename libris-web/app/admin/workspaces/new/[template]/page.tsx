import { notFound } from "next/navigation";
import { getTemplate } from "@/lib/templates/service";
import { getProfileVersion } from "@/lib/profiles/service";
import { resolveTemplate } from "@/lib/templates/resolve";
import { CatalogingForm } from "@/components/admin/cataloging/CatalogingForm";

type Props = {
  params: Promise<{ template: string }>;
};

export default async function TemplatePage({ params }: Props) {
  const { template } = await params;
  const result = await getTemplate(template);

  if (result.status === "not_found") {
    notFound();
  }

  if (result.status !== "ok") {
    throw new Error("Não foi possível carregar o template.");
  }

  if (result.data.entity_type !== "work") {
    notFound();
  }

  const profileId = result.data.profile_id ?? result.data.profile?.id;
  const profileVersion = result.data.profile_version ?? result.data.profile?.version;
  if (!profileId || !profileVersion) throw new Error("O template não referencia um perfil.");
  const profile = await getProfileVersion(profileId, profileVersion);
  if (profile.status !== "ok") throw new Error("Não foi possível carregar o perfil do template.");
  const form = resolveTemplate(result.data, profile.data);

  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">
        {result.data.name}
      </h1>
      <CatalogingForm key={template} template={result.data} form={form} />
      {/* <pre>{JSON.stringify(result.data, null, 2)}</pre> */}
    </main>
  );
}
