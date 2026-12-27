export function auditLookupId(
  entered: string | null | undefined,
  currentId: string | number | null | undefined,
): string {
  const typed = String(entered ?? '').trim();
  if (typed) return typed;
  if (currentId === null || currentId === undefined) return '';
  return String(currentId).trim();
}
