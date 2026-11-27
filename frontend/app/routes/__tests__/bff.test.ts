/**
 * What the `/bff/*` hop must not lose on the way through.
 *
 * Everything the browser sends to Django now passes through this route, so a
 * header or a byte dropped here is a feature broken everywhere at once — and
 * silently, since both ends still answer 200.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('~/lib/auth/session.server', () => ({
  ensureAccessToken: vi.fn(async () => ({ token: 'access-token' })),
}));

const { loader, action } = await import('../bff.$');

type ProxiedCall = { url: string; init: RequestInit };

function captureFetch(response: Response) {
  const calls: ProxiedCall[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return response;
    })
  );
  return calls;
}

/** The route only ever reads `request` off its arguments. */
function args(request: Request) {
  return { request } as never;
}

beforeEach(() => {
  process.env.BFF_PROXY_SECRET = 'shared-secret';
});

afterEach(() => {
  vi.unstubAllGlobals();
  delete process.env.BFF_PROXY_SECRET;
});

describe('request body', () => {
  it('passes bytes through untouched', async () => {
    const calls = captureFetch(new Response('{}'));
    // 0x89 'PNG' — a real file's first bytes, and not valid UTF-8. Read as
    // text they become U+FFFD and the uploaded file is corrupt.
    const png = new Uint8Array([
      0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a,
    ]);
    const body = new Uint8Array([
      ...new TextEncoder().encode(
        '--x\r\nContent-Disposition: form-data; name="attachment"; ' +
          'filename="a.png"\r\n\r\n'
      ),
      ...png,
      ...new TextEncoder().encode('\r\n--x--\r\n'),
    ]);

    await action(
      args(
        new Request('https://sheria.test/bff/api/marketplace/messages/', {
          method: 'POST',
          headers: { 'Content-Type': 'multipart/form-data; boundary=x' },
          body,
        })
      )
    );

    const sent = new Uint8Array(calls[0].init.body as ArrayBuffer);
    expect(sent).toEqual(body);
    // The boundary has to survive too, or Django cannot parse the parts.
    expect((calls[0].init.headers as Headers).get('Content-Type')).toBe(
      'multipart/form-data; boundary=x'
    );
  });

  it('sends no body on a GET', async () => {
    const calls = captureFetch(new Response('{}'));
    await loader(args(new Request('https://sheria.test/bff/api/cases/')));
    expect(calls[0].init.body).toBeUndefined();
  });

  it('forwards JSON with Content-Length so Django can parse it', async () => {
    const calls = captureFetch(new Response('{}'));
    const payload = JSON.stringify({
      email: 'test@example.org',
      password: 'test-placeholder',
      profile: { first_name: 'Test', last_name: 'User' },
    });

    await action(
      args(
        new Request('https://sheria.test/bff/auth/register/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: payload,
        })
      )
    );

    const { url, init } = calls[0];
    expect(url).toMatch(/\/auth\/register\/$/);
    expect(init.body).toBeInstanceOf(ArrayBuffer);
    expect((init.headers as Headers).get('Content-Length')).toBe(
      String(new TextEncoder().encode(payload).byteLength)
    );
    expect(
      JSON.parse(new TextDecoder().decode(init.body as ArrayBuffer))
    ).toEqual(JSON.parse(payload));
    expect((init as RequestInit & { duplex?: string }).duplex).toBeUndefined();
  });

  it('streams multipart uploads only when an explicit length is available', async () => {
    const calls = captureFetch(new Response('{}'));
    const bytes = new TextEncoder().encode(
      '--x\r\nContent-Disposition: form-data; name="a"\r\n\r\nhello\r\n--x--\r\n'
    );
    const request = new Request(
      'https://sheria.test/bff/api/marketplace/messages/',
      {
        method: 'POST',
        headers: {
          'Content-Type': 'multipart/form-data; boundary=x',
          'Content-Length': String(bytes.byteLength),
        },
        body: bytes,
      }
    );

    await action(args(request));
    const upstream = calls[0].init as RequestInit & { duplex?: string };
    expect(upstream.body).toBe(request.body);
    expect(upstream.duplex).toBe('half');
    expect((upstream.headers as Headers).get('Content-Length')).toBe(
      String(bytes.byteLength)
    );
  });
});

describe('the visitor Django is told about', () => {
  it('names the address our edge saw, and signs the claim', async () => {
    const calls = captureFetch(new Response('{}'));

    await loader(
      args(
        new Request('https://sheria.test/bff/api/cases/', {
          // Nginx appends what it saw, so the last entry is the real visitor
          // and the first is whatever the browser decided to claim.
          headers: { 'X-Forwarded-For': '1.1.1.1, 203.0.113.9' },
        })
      )
    );

    const headers = calls[0].init.headers as Headers;
    expect(headers.get('X-Client-Ip')).toBe('203.0.113.9');
    expect(headers.get('X-Proxy-Auth')).toBe('shared-secret');
  });

  it('claims nothing when the secret is not configured', async () => {
    // An unsigned claim is one Django must ignore, so there is no point
    // sending it — and no point pretending this deployment is set up.
    delete process.env.BFF_PROXY_SECRET;
    const calls = captureFetch(new Response('{}'));

    await loader(
      args(
        new Request('https://sheria.test/bff/api/cases/', {
          headers: { 'X-Forwarded-For': '203.0.113.9' },
        })
      )
    );

    const headers = calls[0].init.headers as Headers;
    expect(headers.get('X-Client-Ip')).toBeNull();
    expect(headers.get('X-Proxy-Auth')).toBeNull();
  });

  it('forwards the quota headers the browser does send', async () => {
    const calls = captureFetch(new Response('{}'));

    await loader(
      args(
        new Request('https://sheria.test/bff/api/chatbot/cases/', {
          headers: { 'X-Anon-Id': 'device-123', 'X-Search-Intent': 'search' },
        })
      )
    );

    const headers = calls[0].init.headers as Headers;
    expect(headers.get('X-Anon-Id')).toBe('device-123');
    expect(headers.get('X-Search-Intent')).toBe('search');
    expect(headers.get('Authorization')).toBe('Bearer access-token');
  });
});

describe('the response Django sends back', () => {
  it('keeps the headers that stop Nginx buffering the chat stream', async () => {
    captureFetch(
      new Response('data: hello\n\n', {
        headers: {
          'Content-Type': 'text/event-stream',
          'Cache-Control': 'no-cache',
          'X-Accel-Buffering': 'no',
        },
      })
    );

    const response = await action(
      args(
        new Request('https://sheria.test/bff/api/chatbot/messages/', {
          method: 'POST',
          body: '{}',
        })
      )
    );

    expect(response.headers.get('Content-Type')).toBe('text/event-stream');
    expect(response.headers.get('Cache-Control')).toBe('no-cache');
    expect(response.headers.get('X-Accel-Buffering')).toBe('no');
  });

  it('keeps the filename on a downloaded attachment', async () => {
    captureFetch(
      new Response('pdf-bytes', {
        headers: {
          'Content-Type': 'application/pdf',
          'Content-Disposition': 'attachment; filename="brief.pdf"',
        },
      })
    );

    const response = await loader(
      args(new Request('https://sheria.test/bff/api/marketplace/files/1/'))
    );

    expect(response.headers.get('Content-Disposition')).toBe(
      'attachment; filename="brief.pdf"'
    );
  });

  it('passes the status through unchanged', async () => {
    captureFetch(new Response('{}', { status: 429 }));
    const response = await loader(
      args(new Request('https://sheria.test/bff/api/cases/'))
    );
    expect(response.status).toBe(429);
  });
});
