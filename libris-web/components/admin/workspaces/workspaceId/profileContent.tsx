import { FieldValue } from "@/app/admin/workspaces/[workspaceId]/page";
import { type Section } from "@/lib/cataloging-profiles/form";

export function ProfileContent(
    { sections, content }:
        {
            sections: Section[];
            content: Record<string, unknown>
        }) {

    const known = new Set<string>();
    const rendered = sections.map(section => {
        const fields = section.fields.flatMap(field => {
            if (!(field.id in content)) return [];
            known.add(field.id);
            return [<FieldValue key={field.id} field={field} value={content[field.id]} />];
        });
        return fields.length ?
            <section key={section.id} className="space-y-3 border-t border-default pt-4">
                <h2 className="text-lg font-semibold text-heading">{section.label}</h2>
                {/* <div className="grid gap-3 sm:grid-cols-2">{fields}</div> */}
                <pre>{JSON.stringify(section, null, 2)}</pre>
            </section>
            : null;
    });
    const unknown = Object.fromEntries(Object.entries(content).filter(([key]) => !known.has(key)));
    const hasKnown = sections.some(section => section.fields.some(field => field.id in content));

    if (!hasKnown && Object.keys(unknown).length === 0)
        return <p className="text-sm text-body">Esta revisão ainda não possui metadados preenchidos.</p>;

    return <>
        {
        rendered
        
        }
        {Object.keys(unknown).length > 0 &&
            <section className="space-y-3 border-t border-default pt-4">
                <h2 className="text-lg font-semibold text-heading">Outros valores salvos</h2>
                <FallbackContent content={unknown} /></section>}</>;
}