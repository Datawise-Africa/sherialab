import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

type ErrorDetailLike = {
  message?: unknown;
  detail?: unknown;
};

// Convert typical API error payloads into a single friendly message string
export function formatApiError(data: unknown): string {
  if (!data) return 'An error occurred';

  // If backend already returned a string
  if (typeof data === 'string') return data;

  // Django REST Framework style: { "detail": "..." }
  if (
    typeof data === 'object' &&
    data !== null &&
    'detail' in data &&
    typeof (data as { detail?: unknown }).detail === 'string'
  ) {
    return (data as { detail: string }).detail;
  }

  // Common single-field message
  if (
    typeof data === 'object' &&
    data !== null &&
    'message' in data &&
    typeof (data as { message?: unknown }).message === 'string'
  ) {
    return (data as { message: string }).message;
  }

  // If errors are provided as { field: ["err1", ...] }
  if (typeof data === 'object') {
    const record = data as Record<string, unknown>;
    for (const key of Object.keys(record)) {
      const val = record[key];
      if (!val) continue;
      // Array of messages
      if (Array.isArray(val) && val.length > 0) {
        // items might be strings or objects with a string representation
        const first = val[0];
        if (typeof first === 'string') return first;
        if (typeof first === 'object') {
          // Try common fields
          const firstObj = first as ErrorDetailLike;
          if (firstObj.message) return String(firstObj.message);
          if (firstObj.detail) return String(firstObj.detail);
          // Sometimes DRF ErrorDetail objects come through as repr strings
          const asString = String(first);
          // Match ErrorDetail(string='...') patterns
          const m = asString.match(
            /ErrorDetail\(string=(?:'|")([^'"]+)(?:'|")/
          );
          if (m && m[1]) return m[1];
          // If it looks like a quoted string, extract it
          const m2 = asString.match(/(?:'|")(.*?)(?:'|")/);
          if (m2 && m2[1]) return m2[1];
          // Fallback to stringify inner object
          try {
            return JSON.stringify(first);
          } catch {
            return asString;
          }
        }
      }

      // If field is a string
      if (typeof val === 'string') return val;
    }
  }

  // Last resort
  try {
    return JSON.stringify(data);
  } catch {
    return String(data);
  }
}
