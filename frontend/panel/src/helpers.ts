export function formatApiError(err: unknown): string {
  if (!err) return "Unknown error";
  if (typeof err === "string") return err;
  const obj = err as Record<string, any>;
  if (obj.body?.error) return String(obj.body.error);
  if (obj.body?.message) return String(obj.body.message);
  if (typeof obj.body === "string" && obj.body) return obj.body;
  if (obj.message) return String(obj.message);
  if (obj.error) return String(obj.error);
  try {
    return JSON.stringify(err);
  } catch {
    return String(err);
  }
}
