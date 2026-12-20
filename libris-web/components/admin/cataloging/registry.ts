import { AuthorityField } from "./fields/AuthorityField";
import type { ComponentType } from "react";
import { TextField } from "./fields/TextField";
import { TextareaField } from "./fields/TextareaField";
import { NumberField } from "./fields/NumberField";
import { DateField } from "./fields/DateField";
import { SelectField } from "./fields/SelectField";
import { VocabularyField } from "./fields/VocabularyField";

export type FieldViewProps = {
  name: string;
  label: string;
  required?: boolean;
  readOnly?: boolean;
  repeatable?: boolean;
  placeholder?: string;
  lookup?: { id: string; kind: string };
  options?: string[];
};
export const fieldRegistry: Record<string, ComponentType<FieldViewProps>> = {
  input: TextField,
  text: TextField,
  textarea: TextareaField,
  number: NumberField,
  date: DateField,
  select: SelectField,
  "vocabulary-autocomplete": VocabularyField,
  "authority-autocomplete": AuthorityField,
};
