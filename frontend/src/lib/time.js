export function parseDateValue(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  if (typeof value === "number") return new Date(value);
  if (typeof value !== "string") return null;

  const nativeParsed = new Date(value);
  if (!Number.isNaN(nativeParsed.getTime())) return nativeParsed;

  const normalized = value.includes("T") ? value : value.replace(" ", "T");
  const normalizedFraction = normalized.replace(
    /\.(\d{3})\d+([zZ]|[+-]\d{2}:\d{2})?$/,
    ".$1$2",
  );
  const withZone = /([zZ]|[+-]\d{2}:\d{2})$/.test(normalizedFraction)
    ? normalizedFraction
    : `${normalizedFraction}Z`;
  const parsed = new Date(withZone);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function formatLocalTime(value, options = {}) {
  const parsed = parseDateValue(value);
  if (!parsed) return "Unknown time";
  return parsed.toLocaleTimeString([], options);
}

export function formatLocalDate(value, options = {}) {
  const parsed = parseDateValue(value);
  if (!parsed) return "Unknown date";
  return parsed.toLocaleDateString([], options);
}

export function formatLocalDateTime(value, options = {}) {
  const parsed = parseDateValue(value);
  if (!parsed) return "Unknown time";
  return parsed.toLocaleString([], options);
}
