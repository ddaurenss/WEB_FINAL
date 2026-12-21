import type { FormErrors } from "@/lib/form-problem";

export function FieldMessage({ name, fields, prefix }: { name: string; fields: FormErrors; prefix: string }) {
  return fields[name] ? <span id={`${prefix}-error-${name}`} className="mt-1 block text-sm text-red-700">{fields[name]}</span> : null;
}
