import { describe, it, expect } from 'vitest';
import { envSchema } from './env.schema';

describe('env validation schema', () => {
  it('passes with valid required env vars', () => {
    const result = envSchema.safeParse({
      VITE_API_BASE_URL: 'http://localhost:8080',
    });
    expect(result.success).toBe(true);
  });

  it('fails when VITE_API_BASE_URL is missing', () => {
    const result = envSchema.safeParse({});
    expect(result.success).toBe(false);
  });

  it('fails when VITE_API_BASE_URL is not a valid URL', () => {
    const result = envSchema.safeParse({
      VITE_API_BASE_URL: 'not-a-url',
    });
    expect(result.success).toBe(false);
  });

  it('applies default values for optional fields', () => {
    const result = envSchema.parse({
      VITE_API_BASE_URL: 'http://localhost:8080',
    });
    expect(result.VITE_APP_NAME).toBe('Sheria Lab');
    expect(result.VITE_APP_VERSION).toBe('1.0.0');
    expect(result.VITE_SITE_URL).toBe('https://sherialab.com');
  });

  it('transforms VITE_ENABLE_DEVTOOLS to boolean', () => {
    const result = envSchema.parse({
      VITE_API_BASE_URL: 'http://localhost:8080',
      VITE_ENABLE_DEVTOOLS: 'true',
    });
    expect(result.VITE_ENABLE_DEVTOOLS).toBe(true);
  });

  it('transforms VITE_ENABLE_DEVTOOLS false string to false', () => {
    const result = envSchema.parse({
      VITE_API_BASE_URL: 'http://localhost:8080',
      VITE_ENABLE_DEVTOOLS: 'false',
    });
    expect(result.VITE_ENABLE_DEVTOOLS).toBe(false);
  });

  it('leaves optional fields undefined when not provided', () => {
    const result = envSchema.parse({
      VITE_API_BASE_URL: 'http://localhost:8080',
    });
    expect(result.VITE_GTAG_ID).toBeUndefined();
    expect(result.VITE_SENTRY_DSN).toBeUndefined();
  });

  it('rejects a Google tag ID that could inject script content', () => {
    const result = envSchema.safeParse({
      VITE_API_BASE_URL: 'http://localhost:8080',
      VITE_GTAG_ID: "G-ABC');alert(1);//",
    });
    expect(result.success).toBe(false);
  });

  it('accepts supported Google tag ID formats', () => {
    for (const id of ['G-ABC123', 'GTM-ABC123', 'AW-123456']) {
      const result = envSchema.safeParse({
        VITE_API_BASE_URL: 'http://localhost:8080',
        VITE_GTAG_ID: id,
      });
      expect(result.success).toBe(true);
    }
  });
});
