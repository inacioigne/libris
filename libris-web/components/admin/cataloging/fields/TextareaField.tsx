import { useFormContext, useController } from "react-hook-form";
import type { FieldViewProps } from "../registry";

export function TextareaField({ name, label, required, readOnly, placeholder }: FieldViewProps) {
  const { control } = useFormContext();
  const { field, fieldState } = useController({ name, control });
  return <label className="block space-y-1">
    <span>{label}{required && " (obrigatório)"}</span>
    <textarea {...field} value={field.value ?? ""} required={required} readOnly={readOnly}
      placeholder={placeholder} className="block w-full rounded-lg border border-default p-2"
      aria-invalid={!!fieldState.error} />
    {fieldState.error && <small role="alert">{fieldState.error.message}</small>}
  </label>;
}
