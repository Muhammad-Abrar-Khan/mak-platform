---
name: nextjs-typescript-engineering
description: >-
  Guides Next.js App Router, React and strict TypeScript work: Server vs Client Components, Server Actions, route handlers, data fetching and caching, authentication, accessibility, SEO, testing and performance. Use for Next.js/React/TypeScript implementation or review.
---

# Next.js and TypeScript

- Verify versions in `package.json` (Next, React, TypeScript) before using an API; check the official docs for that version.
- **TypeScript:** `strict: true`; no `any`/unsafe casts without a comment; validate external data at the boundary (Zod or equivalent); derive types from schemas.
- **Server vs Client:** default to Server Components; add `'use client'` only for state, effects or browser APIs; keep secrets and server-only code out of client bundles.
- **Server Actions and route handlers:** treat as public endpoints: validate input, authenticate, authorize, rate limit; never trust client-provided ids.
- **Data/caching:** understand fetch caching and revalidation for the installed version; invalidate deliberately after mutations.
- **Auth:** use a maintained library; httpOnly secure cookies; check authorization on the server for every action.
- **Accessibility and SEO:** semantic HTML, labels, focus management, contrast, metadata API, sitemap/robots, structured data where useful.
- **Testing:** Vitest/Jest for logic, React Testing Library for components, Playwright (project-local dependency) for journeys, axe checks.
- **Performance:** images via `next/image`, dynamic imports, avoid large client bundles, measure Core Web Vitals.
Independent review: `typescript-reviewer`.
