import { notFound } from "next/navigation";
import { getTemplate } from "@/lib/templates/service";
import { CataloguingForm } from "@/components/admin/forms/cataloguingForm";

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

  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">
        {result.data.name}
      </h1>
      <CataloguingForm key={template} template={result.data} />
      {/* <pre>{JSON.stringify(result.data, null, 2)}</pre> */}
    </main>
  );
}