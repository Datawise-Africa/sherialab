import type { Config } from '@react-router/dev/config';

export default {
  ssr: true,
  future: {
    // Route middleware, so a protected route can be refused on the server
    // before it renders — which only becomes possible once the session is a
    // cookie the server can read. See `lib/auth/session.server.ts`.
    v8_middleware: true,
  },
} satisfies Config;
