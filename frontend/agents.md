# Agents

This document describes the automated agents, workflows, and project conventions for the Datawise Frontend UI Service.

## Project Overview

Datawise Africa frontend UI service — a React-based web application for product and category management with a landing page.

## Tech Stack

- **Framework**: React 19 + React Router 7 (SSR enabled) + Vite 7
- **Language**: TypeScript 5.9 (strict mode)
- **Styling**: Tailwind CSS 4 + shadcn/ui + Radix UI
- **State**: Redux Toolkit + redux-persist (auth, theme, filters, modals)
- **Data Fetching**: TanStack React Query
- **Forms**: React Hook Form + Zod validation
- **Animations**: Framer Motion
- **API Client**: Axios
- **Package Manager**: pnpm 9 (Node >= 20)

## Commands

```bash
pnpm dev          # Start dev server
pnpm build        # Production build (react-router build)
pnpm start        # Serve production build
pnpm lint         # tsc --noEmit && eslint .
pnpm lint:fix     # ESLint with --fix
pnpm test         # Vitest (watch mode)
pnpm test:run     # Vitest single run
pnpm test:coverage # Vitest with coverage
pnpm typecheck    # react-router typegen && tsc
```

## Project Structure

```
app/
  routes/              # File-based routing (React Router 7)
    home/index.tsx     # Landing page
    products/          # Products CRUD (index, $id, $id.edit, new)
    categories/        # Categories CRUD (index, $id, $id.edit, new)
  components/
    ui/                # shadcn/ui components (button, card, input, etc.)
    root-layout.tsx    # App shell: nav, footer, theme editor, toaster
    theme-editor.tsx   # Floating gear button for live theme editing
    error-boundary.tsx
    loading-indicator.tsx
    data-table.tsx
  features/
    products/          # Product queries, mutations, query-keys
    categories/        # Category queries, mutations, query-keys
  store/
    index.ts           # Redux store config with persist
    storage.ts         # SSR-safe storage adapter (noop on server)
    theme-sync.tsx     # Syncs Redux theme state to CSS custom properties
    slices/
      theme-slice.ts   # Dark mode, hue values, border radius, fonts
      auth-slice.ts    # Token, user, isAuthenticated
      filter-slice.ts  # Keyed filter state: useAppFilter('products')
      modal-slice.ts   # Type-safe keyed modals: useAppModal<T>('key')
  lib/
    api/client.ts      # Axios instance with auth interceptor
    env.ts             # Zod-validated environment variables
    providers/
      store-provider.tsx  # Redux + PersistGate (SSR-safe)
      query-provider.tsx  # TanStack Query + DevTools (lazy, dev-only)
    utils/seo.ts       # SEO meta tag generation
    table-cols.ts      # TanStack Table column definitions
  root.tsx             # App entry: StoreProvider > QueryProvider > Outlet
  app.css              # Tailwind + shadcn CSS variables
```

## Key Patterns

### SSR Compatibility

- SSR is **enabled** (`react-router.config.ts: ssr: true`)
- `redux-persist` uses a noop storage adapter on the server (`app/store/storage.ts`)
- `PersistGate` and `ThemeSynchronizer` are skipped during SSR
- Always reach for browser globals via `globalThis` — `globalThis.window`, `globalThis.document`, `globalThis.navigator` — and guard with `typeof globalThis.window !== 'undefined'` rather than bare `window`. Makes the "may not exist on server" intent explicit and avoids shadowing surprises.

### State Management

- **Redux Toolkit** for global state (theme, auth, filters, modals)
- **Persisted slices**: `theme` and `auth` (via redux-persist whitelist)
- **Keyed filters**: `useAppFilter('products')` returns scoped filter state + dispatchers
- **Keyed modals**: `useAppModal<T>('key')` returns `{ isOpen, data, open, close, toggle }`
  - Type-safe via `ModalRegistry` interface (declaration merging)
- **Typed hooks**: use `useAppDispatch` and `useAppSelector` (not raw `useDispatch`)

### API Layer

- Axios client at `app/lib/api/client.ts` — reads auth token from Redux store
- Auto-clears auth on 401 responses
- No toast coupling in the API client

### Data Fetching

- TanStack Query for all server state
- Feature-based organization: `features/{domain}/queries.ts`, `mutations.ts`, `query-keys.ts`
- DevTools lazy-loaded only in dev mode

### Env Variables

- Validated via Zod schema at `app/lib/env.ts`
- All must be prefixed with `VITE_`
- Required: `VITE_API_BASE_URL`
- Optional: `VITE_GTAG_ID`, `VITE_SENTRY_DSN`, `VITE_APP_NAME`, `VITE_APP_VERSION`

### Linting & Formatting

- ESLint 9 flat config (`eslint.config.js`) — not `.eslintrc`
- Plugins: typescript-eslint, react, react-hooks, jsx-a11y, prettier
- Husky + lint-staged for pre-commit hooks
- Unused vars pattern: prefix with `_` (e.g., `_unused`)

### Styling

- Tailwind CSS 4 with `@theme` and `@theme inline` directives
- shadcn/ui components in `app/components/ui/`
- CSS variables defined in `:root` and `.dark` in `app/app.css`
- Path alias: `~/` maps to `./app/`

### Animations

- Framer Motion for page transitions and scroll-reveal animations
- Common patterns: `fadeUp`, `staggerContainer`, `staggerItem` variants
- Use `whileInView` with `viewport={{ once: true }}` for scroll triggers
- Use `as const` on easing strings (e.g., `ease: 'easeOut' as const`)

## SEO Meta Tag Guidelines

All route pages use `generateSEOTags()` from `app/lib/utils/seo.ts` (aliased as `~/utils/seo`) to inject SEO meta tags (title, description, Open Graph, Twitter Card) via the `meta` export.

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

## Conventions

- **Imports**: use `~/` alias for app-relative imports
- **Route loaders**: used for SSR meta tags via `generateSEOTags()`
- **Component exports**: default export for route components, named exports for shared components
- **No console.log**: use `console.warn` or `console.error` (eslint rule)
- **File naming**: kebab-case for files, PascalCase for components
- **Tests**: colocated with source (e.g., `query-keys.test.ts`), Vitest globals enabled
- **Zod schemas**: all schemas live in `app/lib/schema/` — never define schemas inside components
- **Readonly props**: all component props must be wrapped with `Readonly<>` (e.g., `({ title, count }: Readonly<MyProps>)`)

---

## Forms — React Hook Form + Zod + Reusable Field Components

All forms must use **React Hook Form** with **Zod** validation via `zodResolver`. Use the reusable field components from `app/components/form-fields/` instead of inline `FormField` renders. This ensures consistent error display, label formatting, and form context integration.

### Available field components

| Component           | Import from                | Use for                               |
| ------------------- | -------------------------- | ------------------------------------- |
| `FormTextField`     | `~/components/form-fields` | Text, email, url, date inputs         |
| `FormTextareaField` | `~/components/form-fields` | Multi-line text inputs                |
| `FormSelectField`   | `~/components/form-fields` | Single-select dropdowns (AsyncSelect) |
| `FormNumberField`   | `~/components/form-fields` | Numeric inputs                        |
| `FormPasswordField` | `~/components/form-fields` | Password inputs                       |
| `FormOtpField`      | `~/components/form-fields` | OTP code inputs                       |

### Single-step form pattern

```tsx
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Form } from '~/components/ui/form';
import { FormTextField, FormTextareaField } from '~/components/form-fields';

const form = useForm<MyInput>({
  resolver: zodResolver(mySchema),
  defaultValues: { name: '', description: '' },
});

return (
  <Form {...form}>
    <form onSubmit={form.handleSubmit(onSubmit)}>
      <FormTextField control={form.control} name="name" label="Name" required />
      <FormTextareaField
        control={form.control}
        name="description"
        label="Description"
      />
    </form>
  </Form>
);
```

### Multi-step form pattern

For multi-step forms, use `MultiStepForm` from `~/components/ui/multi-step-form` inside a `<Form>` provider. Each step component uses `useFormContext` and registers its own validator via `useStepValidator`.

```tsx
// Route component
<Form {...form}>
  <MultiStepForm steps={steps} onSubmit={() => form.handleSubmit(handler)()}>
    {(step) => {
      switch (step.key) {
        case 'basic': return <StepBasicInfo />;
        case 'review': return <StepReview />;
      }
    }}
  </MultiStepForm>
</Form>

// Step component
function StepBasicInfo() {
  const { control, trigger, formState } = useFormContext<MyFormValues>();

  useStepValidator(async () => {
    const fields = ['name', 'description'] as const;
    const valid = await trigger([...fields]);
    if (valid) return { valid: true };
    const errors: Record<string, string> = {};
    for (const key of fields) {
      const err = formState.errors[key];
      if (err?.message) errors[key] = String(err.message);
    }
    return { valid: false, errors };
  });

  return (
    <>
      <FormTextField control={control} name="name" label="Name" required />
      <FormSelectField control={control} name="category" label="Category" options={...} />
    </>
  );
}
```

**Key rules:**

- Never use raw `useState` for form data — always use `useForm`
- Never write inline `FormField` + `FormItem` + `FormControl` + `FormMessage` — use the field components
- For selects with numeric IDs, keep them as strings in the form schema and coerce to numbers on submit via `createDatasetSchema.parse(data)`
- `MultiStepForm` supports `renderHeader` and `renderFooter` props that receive a `StepNavigation` context for custom stepper/navigation UI

---

## File Uploads — `useFileUpload` hook + `DropZone`

Use the `useFileUpload` hook (`app/hooks/use-file-upload.ts`) for all file upload state management. It pairs directly with the `DropZone` component (`app/components/ui/drop-zone.tsx`).

### Hook options

| Option         | Type                             | Default             | Description                                           |
| -------------- | -------------------------------- | ------------------- | ----------------------------------------------------- |
| `multiple`     | `boolean`                        | `false`             | Single file or multiple files mode                    |
| `output`       | `'file' \| 'base64' \| 'blob'`   | `'file'`            | Data format stored in `ManagedFile.data`              |
| `preview`      | `boolean`                        | `false`             | Generate object URL previews for images               |
| `maxFiles`     | `number`                         | `1` / `10`          | Max files (defaults depend on `multiple`)             |
| `maxSizeBytes` | `number`                         | `100 * 1024 * 1024` | Max file size in bytes                                |
| `accept`       | `string[]`                       | —                   | MIME types or extensions (e.g. `[".pdf", "image/*"]`) |
| `onFileChange` | `(files: ManagedFile[]) => void` | —                   | Fires on every add/remove/clear                       |

### Single-file mode

```tsx
const { file, addFiles, remove, error } = useFileUpload({
  output: 'base64',
  preview: true,
  accept: ['image/*'],
});

<DropZone onFiles={addFiles} accept="image/*" multiple={false} />;
{
  file?.preview && <img src={file.preview} alt={file.name} />;
}
```

### Multiple-file mode

```tsx
const { files, addFiles, remove, clear, getData, error } = useFileUpload({
  multiple: true,
  output: 'base64',
  preview: true,
  maxFiles: 5,
  maxSizeBytes: 20 * 1024 * 1024,
  accept: ['.pdf', '.csv', 'image/*'],
  onFileChange: (newFiles) => {
    form.setValue(
      'attachments',
      newFiles.map((f) => f.data as string)
    );
  },
});

<DropZone
  onFiles={addFiles}
  accept=".pdf,.csv,image/*"
  hint="Max 20 MB per file"
/>;

{
  files.map((f) => (
    <div key={f.key}>
      {f.preview && <img src={f.preview} alt={f.name} />}
      <span>
        {f.name} ({f.size} bytes)
      </span>
      <button onClick={() => remove(f.key)}>Remove</button>
    </div>
  ));
}
```

### Return shape

**Single mode** (`multiple: false`): `file`, `files`, `addFiles`, `remove`, `clear`, `getData`, `error`, `isProcessing`, `clearError`

**Multiple mode** (`multiple: true`): `files`, `addFiles`, `remove(key)`, `removeAt(index)`, `clear`, `getData`, `error`, `isProcessing`, `clearError`

### Key rules

- `DropZone.onFiles` accepts `FileList | File[] | File` — pass `addFiles` directly, no wrapper needed
- Previews are auto-revoked on remove/clear/unmount — no manual cleanup
- Use `onFileChange` to sync files into React Hook Form via `form.setValue`
- `getData()` returns typed data matching the `output` format (`File`, `string`, or `Blob`)

## CI/CD Agents

Two workflows — keep it lean. PR checks happen on every PR; releases happen on `main`.

### 1. PR Validation Workflow

**File:** `.github/workflows/main.yml`
**Trigger:** Pull requests targeting `main` or `dev` branches

| Job                  | Description                                                                                                    |
| -------------------- | -------------------------------------------------------------------------------------------------------------- |
| **Lint Code**        | Checks out code, installs dependencies via `pnpm`, and runs `pnpm lint` (TypeScript type-check + ESLint)       |
| **Security Scan**    | Installs dependencies and runs a production build (`pnpm build`) to verify the project compiles without errors |
| **PR Notification**  | Sends a Slack notification to the `#code-reviews` channel with PR status, branch, and author details           |

### 2. Release (Changesets)

**File:** `.github/workflows/release.yml`
**Trigger:** Push to `main`

Owns versioning, `CHANGELOG.md`, GitHub Releases, and Slack release announcements. Uses [`changesets/action@v1`](https://github.com/changesets/action).

**Flow:**

1. On push to `main`, the action checks for pending `.changeset/*.md` files.
2. If pending changesets exist → opens (or updates) a single "Version Packages" PR that bumps `package.json`, rewrites `CHANGELOG.md`, and deletes consumed changeset files.
3. When that PR merges → the same workflow tags `vX.Y.Z`, creates a GitHub Release, and posts to Slack (`#releases`).

The full contributor guide lives in [`RELEASE.md`](../RELEASE.md). Contributors add a changeset with `pnpm changeset` on each user-visible PR; the workflow handles everything else.

## Local Agents

### Pre-commit Hooks (Husky + lint-staged)

**Config:** `.husky/pre-commit`

Runs lint-staged on every commit to automatically lint and format staged files before they are committed. This ensures code quality standards are enforced locally before reaching CI.

### Changesets CLI

**Commands:** `pnpm changeset`, `pnpm changeset:status`, `pnpm changeset:version`

Used to record user-visible changes intent files in `.changeset/`. The release workflow consumes them on `main`; locally you'll typically only run `pnpm changeset` to add one for your PR. See [`RELEASE.md`](../RELEASE.md) for the full flow.

## Agent Summary

| Agent            | Scope                          | When               |
| ---------------- | ------------------------------ | ------------------ |
| PR Validation    | Lint + Build + Slack           | PR to `main`/`dev` |
| Release          | Version + GH Release + Slack   | Push to `main`     |
| Husky pre-commit | Lint staged files              | Every local commit |

---

## useEffectEvent for Effects with Latest Values

Use `useEffectEvent` (React 19) when an effect needs to read the latest state/props without re-triggering. This replaces ref-based workarounds and avoids stale closures.

**Why:** Prevents unnecessary effect re-runs while still reading fresh values. The callback always sees the latest render values, and the effect only re-synchronizes on its actual dependencies.

**Pattern:**

```ts
const onDialogOpened = useEffectEvent((entity: Entity | null) => {
  if (!entity) return; // early return offloads conditions from useEffect
  form.reset({ name: entity.name });
  setPreview(entity.image_url);
});

useEffect(() => {
  if (isOpen && isEditing) {
    onDialogOpened(entity); // pass data as args
  }
}, [isOpen, isEditing, entity]);
```

**Rules:**

- Only call from inside `useEffect`, never during render
- Do NOT add to dependency arrays
- Use early returns inside the callback

---

## Styling — `cn()` Utility

For conditional or merged class names, always use `cn()` from `~/lib/utils`:

```ts
import { cn } from '~/lib/utils';
// Merge base classes with conditional and override classes
cn('base-class', isActive && 'active-class', className);
```

Never use string concatenation or template literals for conditional Tailwind classes.

---

## Browser Automation with Playwright MCP

The Playwright MCP server is configured in `.mcp.json` at project root:

```json
{
  "mcpServers": {
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@playwright/mcp@latest"],
      "env": { "BROWSER": "chromium" }
    }
  }
}
```

### Workflow

1. **Navigate** — Use `browser_navigate` to open pages (`http://localhost:5173/...`)
2. **Inspect** — Use `browser_snapshot` to get the page's accessibility tree (element refs, text, structure)
3. **Interact** — Use `browser_click`, `browser_type`, `browser_fill_form` with element `ref` from snapshots
4. **Screenshot** — Use `browser_take_screenshot` to capture visual state
5. **Close** — Use `browser_close` to reset browser state if file chooser modals or other state gets stuck

### Screenshot Convention

Store screenshots in `.playwright-mcp/screenshots/` grouped by page:

```
.playwright-mcp/screenshots/
├── landing/
│   ├── mobile-375.png
│   ├── tablet-768.png
│   └── desktop-1440.png
├── products/
│   ├── mobile-375.png
│   ├── tablet-768.png
│   └── desktop-1440.png
├── categories/
│   ├── mobile-375.png
│   ├── tablet-768.png
│   └── desktop-1440.png
└── <page-name>/
    └── ...
```

### Responsive Testing Viewports

| Device  | Width | Height |
| ------- | ----- | ------ |
| Mobile  | 375   | 812    |
| Tablet  | 768   | 1024   |
| Desktop | 1440  | 900    |

Use `browser_resize` before taking screenshots at each viewport.

### Known Limitations

- **File chooser dialogs:** Clicking file upload buttons triggers native OS file pickers that queue up in Playwright. If stuck, use `browser_close` to reset and `browser_navigate` to re-open the page. The file upload works fine in real browsers.
- **Snapshot vs Screenshot:** `browser_snapshot` returns the accessibility tree (needed to get element refs for interaction). `browser_take_screenshot` returns a visual image (for review only, can't interact based on it).

---

## Contribution Guide

See `CONTRIBUTING.md` for the full guide. Key points below.

### Commit Message Format

Follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>(<scope>): <subject>

<body> (optional)

<footer> (optional)
```

**Types:**

| Type       | Description                                     | Example                                         |
| ---------- | ----------------------------------------------- | ----------------------------------------------- |
| `feat`     | New feature                                     | `feat(products): add product image gallery`     |
| `fix`      | Bug fix                                         | `fix(auth): resolve token refresh loop`         |
| `docs`     | Documentation only                              | `docs: update API client usage in README`       |
| `style`    | Formatting, missing semicolons (no code change) | `style: fix indentation in layout`              |
| `refactor` | Code change that neither fixes nor adds         | `refactor(store): simplify auth slice logic`    |
| `test`     | Adding or updating tests                        | `test(categories): add mutation hook tests`     |
| `chore`    | Build, tooling, CI, dependencies                | `chore: update eslint config`                   |
| `perf`     | Performance improvement                         | `perf(queries): reduce product list re-renders` |
| `ci`       | CI/CD configuration                             | `ci: add preview deploy workflow`               |
| `revert`   | Revert a previous commit                        | `revert: revert feat(products) commit abc1234`  |

**Scopes:** `products`, `categories`, `auth`, `ui`, `forms`, `store`, `api`, `routes`, `config`, `theme`. Scope is optional but encouraged.

**Subject rules:**

- Lowercase, imperative mood, no period, max 72 characters
- Good: `feat(products): add draft saving support`
- Bad: `feat(products): Added draft saving support.`

**Breaking changes:** Add `!` after type or `BREAKING CHANGE:` in footer:

```
feat(api)!: change pagination response format

BREAKING CHANGE: PaginatedResponse now uses `items` instead of `data`
```

### Branch Naming

Use the format: `<type>/<short-description>`

```
feat/product-image-gallery
fix/auth-redirect-loop
chore/update-dependencies
refactor/simplify-filter-slice
```

### PR Title

Follow the same commit message format:

```
feat(products): add product image gallery
fix(auth): resolve token refresh loop
```

### Before Pushing

```bash
pnpm lint:fix && pnpm typecheck
```
