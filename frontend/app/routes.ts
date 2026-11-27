/**
 * routes.ts — React Router 7 route configuration
 *
 * Uses @react-router/dev/routes conventions (layout, index, route).
 *
 * Structure:
 *   layout(root-layout)
 *     index  → home
 *     route  → dashboard
 *     route  → search
 *     route  → profile
 *     route  → marketplace discovery (find-legal-help, lawyers, firms)
 *   route    → login          (standalone, no shell)
 *   route    → register       (standalone, no shell)
 *   route    → forgot-password(standalone, no shell)
 *   route    → join-marketplace (standalone, no account required)
 *   route    → chatbot        (full-screen, own nav)
 *   route    → sitemap.xml    (special endpoint)
 *   route    → .well-known    (special endpoint)
 */

import {
  type RouteConfig,
  index,
  layout,
  route,
} from '@react-router/dev/routes';

export default [
  // ── Layout shell: nav + outlet + footer ──────────────────────────────────
  layout('components/root-layout.tsx', [
    index('routes/home/index.tsx'),
    route('dashboard', 'routes/dashboard/index.tsx'),

    // Marketplace dashboards — one per identity, and an account has exactly
    // one. Each route refuses the accounts it is not for (see
    // `lib/auth/middleware.server.ts`) rather than rendering an empty version
    // of somebody else's page.
    route('dashboard/client', 'routes/dashboard/client.tsx'),
    route('dashboard/lawyer', 'routes/dashboard/lawyer.tsx'),
    route('dashboard/firm', 'routes/dashboard/firm.tsx'),
    route('search', 'routes/search/index.tsx'),
    route('constitution', 'routes/constitution/index.tsx'),
    route('privacy', 'routes/privacy/index.tsx'),
    route('profile', 'routes/profile/index.tsx'),

    // ── Marketplace: public discovery (spec §82) ──────────────────────────
    // Browsing is open; sign-in is prompted at Contact, not here.
    route('find-legal-help', 'routes/marketplace/find-legal-help.tsx'),
    route('lawyers', 'routes/marketplace/lawyers.tsx'),
    route('lawyers/:id', 'routes/marketplace/lawyer-profile.tsx'),
    route('firms', 'routes/marketplace/firms.tsx'),
    route('firms/:id', 'routes/marketplace/firm-profile.tsx'),

    // ── Marketplace: legal requests (auth required, gated in-page) ─────────
    // One inbox serves both the individual and firm-admin hats, so there is a
    // single `inbox` route rather than one per role.
    route('marketplace/requests', 'routes/marketplace/requests.tsx'),
    route('marketplace/requests/:id', 'routes/marketplace/request-detail.tsx'),
    route('marketplace/inbox', 'routes/marketplace/inbox.tsx'),

    // ── Marketplace: conversations (opened by acceptance, never directly) ──
    route('marketplace/conversations', 'routes/marketplace/conversations.tsx'),
    route(
      'marketplace/conversations/:id',
      'routes/marketplace/conversation-detail.tsx'
    ),

    // ── Marketplace: reviews ──────────────────────────────────────────────
    route('marketplace/reviews', 'routes/marketplace/reviews.tsx'),
    route('marketplace/invitations', 'routes/marketplace/invitations.tsx'),

    // ── Admin surface: superuser-only ─────────────────────────────────────
    // Nested inside the app shell, not beside it: admin is a section of the
    // product, so it shares the same rail and the same chrome.
    layout('components/admin-layout.tsx', [
      route('admin/dashboard', 'routes/admin/dashboard.tsx'),
      route('admin/logs', 'routes/admin/logs.tsx'),
      route('admin/chat-logs', 'routes/admin/chat-logs._index.tsx'),
      route('admin/chat-logs/:id', 'routes/admin/chat-logs.$id.tsx'),
      route('admin/marketplace', 'routes/admin/marketplace.tsx'),
      route('admin/applications', 'routes/admin/applications.tsx'),
      route('admin/roster-requests', 'routes/admin/roster-requests.tsx'),
      route('admin/reviews', 'routes/admin/reviews.tsx'),
    ]),
  ]),

  // ── Server-side session + API proxy (auth spike) ─────────────────────────
  // Resource routes, no UI: the browser posts credentials to `/session` and
  // calls Django through `/bff/*`, so tokens stay in an httpOnly cookie.
  route('session', 'routes/session.ts'),
  route('bff/*', 'routes/bff.$.ts'),

  // ── Auth routes: standalone full-page ────────────────────────────────────
  route('login', 'routes/auth/login.tsx'),
  route('register', 'routes/auth/register.tsx'),
  route('verify-email', 'routes/auth/verify-email.tsx'),
  route('forgot-password', 'routes/auth/forgot-password.tsx'),

  // ── Chatbot: full-screen, own nav, no footer ──────────────────────────────
  route('chatbot', 'routes/chat/index.tsx'),

  // ── Case preview: standalone focused page (opened in a new tab) ───────────
  route('cases/:id', 'routes/cases/$id.tsx'),

  // ── Marketplace join: anonymous, outside the app shell ───────────────────
  // Applying creates no account, so there is no session for the shell's nav to
  // reflect; approval is what mints the login.
  route('join-marketplace', 'routes/marketplace/join.tsx'),
  route('marketplace/activate/:uid/:token', 'routes/marketplace/activate.tsx'),

  // ── Past-client review invitation: anonymous, outside the app shell ───────
  // The recipient has no account and arrived from a link their advocate sent;
  // the marketing nav would be noise around the one thing they came to do.
  route('review-invitation/:token', 'routes/marketplace/review-invitation.tsx'),

  // ── Special endpoints (outside layout) ────────────────────────────────────
  route('robots.txt', 'routes/robots.txt.ts'),
  route('llms.txt', 'routes/llms.txt.ts'),
  route('llms-full.txt', 'routes/llms-full.txt.ts'),
  route('sitemap.xml', 'routes/sitemap.xml.ts'),
  route(
    '.well-known/appspecific/com.chrome.devtools.json',
    'routes/[.]well-known.appspecific.[com.chrome.devtools.json].ts'
  ),
] satisfies RouteConfig;
