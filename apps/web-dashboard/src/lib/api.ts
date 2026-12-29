export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Call the API through the dashboard's server. */
export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(`/api/backend/${path}`, {
      method,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The dashboard server cannot be reached");
  }
  if (!answer.ok) throw await errorFrom(answer);
  return answer.json();
}

export async function errorFrom(answer: Response): Promise<ApiError> {
  let message = `The request failed with status ${answer.status}`;
  try {
    const { error } = await answer.json();
    const fields: { field: string; message: string }[] = error.fields ?? [];
    const details = fields.map((f) => `${f.field.replace(/^body\./, "")}: ${f.message}`);
    message = [error.message, ...details].join(". ");
  } catch {
    // Not one of our own errors, so there is nothing better to show.
  }
  return new ApiError(answer.status, message);
}

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}
