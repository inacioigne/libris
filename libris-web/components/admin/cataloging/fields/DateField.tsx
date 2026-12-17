import { useFormContext, useController } from "react-hook-form";
import type { FieldViewProps } from "../registry";
export function DateField({ name, label, required, readOnly }: FieldViewProps) { const { control } = useFormContext(); const { field } = useController({ name, control }); return <label className="block space-y-1"><span>{label}{required && " (obrigatório)"}</span><input {...field} type="date" value={field.value ?? ""} required={required} readOnly={readOnly} className="block w-full rounded-lg border border-default p-2" /></label>; }
