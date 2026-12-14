"use client";
import { useEffect, useRef, useState } from "react";
import { record, type Field, type Section } from "@/lib/cataloging-profiles/form";

function Languages({select}: {select: (uri: string) => void}) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<{uri: string; label: string}[] | null>([]);
  useEffect(() => {
    let active = true;
    const timer = setTimeout(async () => {
      const { searchLanguages } = await import("./languages");
      const options = await searchLanguages(query).catch(() => null);
      if (active) setItems(options);
    }, 250);
    return () => { active = false; clearTimeout(timer); };
  }, [query]);
  return <div><label>Buscar idioma <input value={query} onChange={e => setQuery(e.target.value)} /></label>
    {items === null ? <p>Fonte de idiomas indisponível.</p> : <ul>{items.map(i =>
      <li key={i.uri}><button type="button" onClick={() => select(i.uri)}>{i.label}</button></li>)}</ul>}</div>;
}

type Props = {field: Field; value: unknown; change: (value: unknown) => void; readOnly: boolean};
function FieldEditor({field, value, change, readOnly}: Props) {
  const many = field.max_occurs !== 1;
  const values = many ? Array.isArray(value) ? value : [] : [value];
  const [keys, setKeys] = useState(() => values.map((_, i) => i));
  const next = useRef(keys.length);
  const control = field.ui.control;
  const languages = field.lookup?.kind === "vocabulary" && field.lookup.id === "loc-languages";
  const supported = ["group", "text", "textarea"].includes(control) || control === "autocomplete" && languages;
  return <fieldset className="space-y-2 rounded border p-3">
    <legend>{field.ui.label}</legend>
    {field.required_on_publish && <small>Obrigatório para publicar</small>}
    <p>{field.ui.help}</p>
    {!supported && <p>{control === "autocomplete" ? "Fonte indisponível: " + field.lookup?.id : "Controle não suportado: " + control}</p>}
    {values.map((item, i) => {
      function update(v: unknown) { change(many ? values.map((old, j) => i === j ? v : old) : v); }
      const input = { "aria-label": field.ui.label, readOnly, value: typeof item === "string" ? item : "",
        className: "block w-full rounded border p-2", onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => update(e.target.value) };
      const group = record(item) ? item : {};
      return <div key={keys[i]} className="space-y-2">
        {control === "group" ? field.fields?.map(child => <FieldEditor key={child.id} field={child}
          readOnly={readOnly} value={group[child.id]} change={v => update({...group, [child.id]: v})} />)
          : control === "text" ? <input {...input} /> : control === "textarea" ? <textarea {...input} />
          : <><output>{typeof item === "string" ? item : JSON.stringify(item)}</output>
            {control === "autocomplete" && languages && !readOnly && <Languages select={update} />}</>}
        {many && supported && !readOnly && <button type="button" onClick={() => {
          setKeys(keys.filter((_, j) => j !== i)); change(values.filter((_, j) => j !== i));
        }}>Remover {field.ui.label}</button>}
      </div>;
    })}
    {many && supported && !readOnly && (field.max_occurs === null || values.length < field.max_occurs) &&
      <button type="button" onClick={() => {
        setKeys([...keys, next.current++]); change([...values, control === "group" ? {} : ""]);
      }}>Adicionar: {field.ui.label}</button>}
  </fieldset>;
}

export function ProfileForm({sections, initial, readOnly}: {
  sections: Section[]; initial: Record<string, unknown>; readOnly: boolean;
}) {
  const [content, setContent] = useState(initial);
  return <div className="space-y-4">
    <p role="status">{readOnly ? "Catalogação publicada · Somente leitura" :
      content !== initial ? "Alterações locais pendentes de salvamento." : "Edição local, sem salvamento."}</p>
    {sections.map(section => <section key={section.id} className="space-y-3">
      <h3 className="text-lg font-semibold">{section.label}</h3>
      {section.fields.map(field => <FieldEditor key={field.id} field={field} value={content[field.id]}
        readOnly={readOnly} change={v => setContent(old => ({...old, [field.id]: v}))} />)}
    </section>)}
  </div>;
}
