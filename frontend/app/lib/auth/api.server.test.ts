import { describe, expect, it } from 'vitest';
import { bffTargetPath, clientIpFrom } from './api.server';

describe('bffTargetPath', () => {
  // The whole point: a trailing slash survives. Django's APPEND_SLASH cannot
  // redirect a POST without dropping its body, so losing it broke every write.
  it('keeps the trailing slash', () => {
    expect(bffTargetPath('/bff/api/chatbot/conversations/')).toBe(
      'api/chatbot/conversations/'
    );
  });

  it('leaves a slashless path alone', () => {
    expect(bffTargetPath('/bff/api/health')).toBe('api/health');
  });

  it('handles the bare prefix', () => {
    expect(bffTargetPath('/bff/')).toBe('');
    expect(bffTargetPath('/bff')).toBe('');
  });
});

describe('clientIpFrom', () => {
  const withForwardedFor = (value?: string) =>
    new Request(
      'https://sheria.test/bff/api/cases/',
      value ? { headers: { 'X-Forwarded-For': value } } : undefined
    );

  it('reads the right-most entry, which is the one Nginx appended', () => {
    expect(clientIpFrom(withForwardedFor('1.1.1.1, 203.0.113.9'))).toBe(
      '203.0.113.9'
    );
  });

  it('ignores what the browser claimed in front of it', () => {
    // Both visitors are the same machine, so they must land in one bucket
    // however they decorate the header.
    expect(clientIpFrom(withForwardedFor('9.9.9.9, 203.0.113.9'))).toBe(
      clientIpFrom(withForwardedFor('203.0.113.9'))
    );
  });

  it('is null in development, where nothing sits in front of us', () => {
    expect(clientIpFrom(withForwardedFor())).toBeNull();
  });

  it('survives a header of separators', () => {
    expect(clientIpFrom(withForwardedFor(' , , '))).toBeNull();
  });
});
