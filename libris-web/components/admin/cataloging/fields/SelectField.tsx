import { useController, useFormContext } from "react-hook-form";
import type { FieldViewProps } from "../registry";

export function SelectField({ name, label, required, readOnly, options = [] }: FieldViewProps) {
  const { control } = useFormContext();
  const { field, fieldState } = useController({ name, control });
  return <label className="block space-y-1">
    <span>{label}{required && " (obrigatório)"}</span>
    <select {...field} value={field.value ?? ""} required={required} disabled={readOnly}
      aria-invalid={!!fieldState.error} className="block w-full rounded-lg border border-default p-2">
      <option value="">Selecione…</option>
      {options.map(value => <option key={value} value={value}>{value}</option>)}
    </select>
    {fieldState.error && <small role="alert">{fieldState.error.message}</small>}
  </label>;
}
