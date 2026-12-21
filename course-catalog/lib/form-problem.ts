export type FormErrors = Record<string, string>;

export async function readFormProblem(response: Response): Promise<{ message: string; fields: FormErrors }> {
  const body = await response.json().catch(() => ({})) as {
    detail?: string; title?: string; type?: string; errors?: Array<{ field: string; message: string }>;
  };
  const fields: FormErrors = {};
  for (const error of body.errors ?? []) {
    if (error.field && error.message) fields[error.field] = error.message;
  }
  return { message: body.detail ?? body.title ?? `Ошибка ${response.status}`, fields };
}

export function fieldAccessibility(name: string, fields: FormErrors, prefix: string) {
  return {
    "aria-invalid": fields[name] ? true : undefined,
    "aria-describedby": fields[name] ? `${prefix}-error-${name}` : undefined,
  };
}
