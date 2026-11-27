# Sheria Lab UI

Datawise Africa Sheria Lab — a chat-first interface for legal research and Q&A, built with React Router 7, TanStack Query, and TypeScript.

## Quick Start

**Prerequisites:** Node.js 20+, pnpm 9+

```bash
pnpm install
cp .env.example .env   # Set VITE_API_BASE_URL
pnpm dev               # http://localhost:3000
```

## Scripts

| Command                 | Description                                                               |
| ----------------------- | ------------------------------------------------------------------------- |
| `pnpm dev`              | Start dev server                                                          |
| `pnpm build`            | Production build                                                          |
| `pnpm start`            | Serve production build                                                    |
| `pnpm lint`             | Type-check + ESLint                                                       |
| `pnpm lint:fix`         | ESLint with `--fix`                                                       |
| `pnpm format`           | Prettier write                                                            |
| `pnpm typecheck`        | React Router typegen + `tsc`                                              |
| `pnpm test`             | Run tests (watch mode)                                                    |
| `pnpm test:run`         | Run tests (single run)                                                    |
| `pnpm test:coverage`    | Tests with coverage                                                       |
| `pnpm changeset`        | Add a changeset for the current branch (see [`RELEASE.md`](./RELEASE.md)) |
| `pnpm changeset:status` | Show pending changesets and the version they'd produce                    |

## Tech Stack

- **React 19** + **React Router 7** (SSR enabled)
- **TypeScript 5.9** (strict mode)
- **Tailwind CSS 4** + **shadcn/ui** + **Radix UI**
- **Redux Toolkit** + redux-persist (auth, theme, filters, modals)
- **TanStack Query** for server state
- **React Hook Form** + **Zod** for forms/validation
- **Framer Motion** for animations
- **Axios** for API calls
- **Vitest** + React Testing Library

## Project Structure

```sh
app/
  routes/           # File-based routes — *.tsx per page
  components/
    ui/             # shadcn/ui primitives
    <domain>/       # Domain UI groups
    form-fields/    # RHF + Zod field wrappers
    layout/         # Shell — navbar, footer, page-header
  features/<domain>/  # Server-state per domain — queries.ts, mutations.ts, query-keys.ts
  hooks/            # Reusable hooks — use-*.ts
  store/
    slices/         # Redux slices — *-slice.ts (auth, theme, filter, modal)
    index.ts, storage.ts, theme-sync.tsx
  lib/
    api/            # Axios client + interceptors
    providers/      # Redux + Query providers
    schema/         # Zod schemas
    types/          # Shared TS types
    utils/          # Helpers — seo, toast, format, …
    env.ts
  root.tsx, routes.ts, app.css

.changeset/         # Changesets config + pending intent files
../.github/workflows/ # Central monorepo CI and controlled frontend release
```

**Conventions:** kebab-case filenames, PascalCase exports. Each feature module owns its `queries.ts` / `mutations.ts` / `query-keys.ts` trio. Slice files end in `-slice.ts`; hook files start with `use-`. Path alias `~/` maps to `./app/`.

## Environment Variables

```env
VITE_API_BASE_URL=http://localhost:3000/api  # Required
VITE_APP_NAME=Datawise Frontend              # Optional
VITE_GTAG_ID=G-XXXXXXXXXX                   # Optional
```

## Adding shadcn Components

```bash
pnpm dlx shadcn@latest add [component-name]
```

## Releases

This project retains **Changesets** for release notes/version intentions, but the monorepo uses **manual, reviewed production deployment workflows** in `../.github/workflows/`. The previous automatic Changesets release workflow is not enabled. The optional changelog workflow described below is historical, not active. The contribution flow:

1. In your PR run `pnpm changeset`, pick a bump type, and commit the generated `.changeset/<slug>.md` file.
2. On merge to `main`, the release workflow opens (or updates) a "Version Packages" PR.
3. Merging that PR tags `vX.Y.Z`, creates the GitHub Release, and posts to Slack (`#releases`).

See [`../docs/PRODUCTION_DEPLOYMENT.md`](../docs/PRODUCTION_DEPLOYMENT.md) for the authoritative production release process. `RELEASE.md` is retained as a legacy Changesets guide.

## Contributing

1. Follow existing folder structure and patterns
2. Run `pnpm lint:fix && pnpm format` before committing (Husky + lint-staged enforce this)
3. Use `~/` import alias for app-relative paths
4. Add SEO meta tags for new pages via `generateSEOTags()`
5. Add a changeset (`pnpm changeset`) for any user-visible change

See [`CONTRIBUTING.md`](./CONTRIBUTING.md) for commit conventions, branch naming, and the local dev checklist.

## SEO Meta Tag Guidelines

All route pages use `generateSEOTags()` from `app/lib/utils/seo.ts` to inject SEO meta tags (title, description, Open Graph, Twitter Card) via the `meta` export.

### Meta Description Rules

- **Keep descriptions under 155 characters** — Google truncates or replaces longer descriptions with auto-generated snippets from page content
- **Use imperative, benefit-driven language** — describe what the page offers, not just what the company does
- **Match visible page content** — Google is more likely to use your meta description if it closely reflects the actual text on the page
- **No duplicate descriptions** — each route must have a unique description

### Meta Title Rules

- **Keep titles under 60 characters** — Google truncates longer titles
- **Format**: `Page Name | Datawise Africa` or `Datawise Africa - Page Name`
- **Include primary keyword** near the start of the title

### Verifying SEO Tags

- SSR renders all meta tags in the initial HTML response — verify with: `curl -s https://datawiseafrica.com | grep 'meta name="description"'`
- After deploying changes, request re-indexing via **Google Search Console** (URL Inspection > Request Indexing)
- Use `robots.txt` and `sitemap.xml` (both configured) to guide crawlers

### `generateSEOTags()` Usage

```ts
export function meta(_args: Route.MetaArgs) {
  return [
    ...generateSEOTags({
      title: 'Page Title | Datawise Africa', // < 60 chars
      description: 'Concise page description under 155 characters.',
      url: href('/page-path'),
      keywords: 'comma, separated, keywords',
      image: '/optional-image.png', // defaults to datawise logo
    }),
  ];
}
```
