import axios from 'axios';

const FIELD_PREFIX_RE = /^[a-z_][a-z0-9_]*:\s*/i;

const stripFieldPrefix = (message: string) =>
  message.replace(FIELD_PREFIX_RE, '');

const firstString = (value: unknown): string | null => {
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) {
    for (const item of value) {
      const found = firstString(item);
      if (found) return found;
    }
  }
  return null;
};

export function getApiErrorMessage(
  error: unknown,
  fallback = 'Something went wrong. Please try again.'
): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data;

    if (data && typeof data === 'object') {
      const record = data as Record<string, unknown>;

      if (typeof record.detail === 'string') {
        return stripFieldPrefix(record.detail);
      }
      if (typeof record.message === 'string') {
        return stripFieldPrefix(record.message);
      }

      for (const value of Object.values(record)) {
        const msg = firstString(value);
        if (msg) return stripFieldPrefix(msg);
      }
    }

    if (typeof data === 'string' && data.trim()) {
      return stripFieldPrefix(data);
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return fallback;
}
