---
name: cms-playbooks
description: >-
  Multi-CMS reference and safe-change playbook for /mak covering Umbraco, Sitecore, WordPress, Sanity, Contentful, Strapi, and AEM. Use when onboarding, auditing, troubleshooting, securing, optimizing, or making safe edits to an existing CMS project.
---

Load when: working on any existing or greenfield CMS site (Umbraco, Sitecore, WordPress, Sanity, Contentful, Strapi, or AEM), verifying CMS fingerprints, checking common admin/secret exposures, or planning safe content/schema changes.

Delegate to (do not duplicate): `umbraco-delivery-conventions` / `umbraco-specialist` / `umbraco-version-guard` (Umbraco), `sitecore-helix-unicorn` / `sitecore-specialist` (Sitecore), `wordpress-router` / `wp-*` (WordPress), `cms-content-modeling`, `repository-onboarding`, `documentation-lookup` *(required for Sanity, Contentful, Strapi, AEM — no dedicated installed skill)*.

# CMS Playbooks (7 Platforms)

## 1. Safe-Change & Workspace Hygiene Protocol (Every Existing CMS)
1. **Onboard first:** run `repository-onboarding` (and `mak-registry.py project <cwd>`) and read project instruction files before editing anything.
2. **Branch-only versioning (NO duplicate folders):** NEVER copy project directories or create sibling `*-old`, `*-v2`, `*-backup`, `*-ticket`, `*-verify-*`, or dated folders beside a repository, and never leave stray `.tmp` files. Isolate work **only** via Git branches (`feat/<slug>`, `fix/<ticket>`, subject to git approval rules) or in-place edits. Scratch files live only in OS temp or a gitignored repo-local folder and are deleted when done.
3. **Preview/staging before prod:** verify changes locally or in staging; never edit live production content/schemas directly.
4. **No destructive migrations:** keep explicit source-to-target maps, preserve URLs/301s/canonicals/`hreflang`, and keep reversible backups/serialization diffs inside Git or owner-managed storage.
5. **Verify official docs** for Sanity, Contentful, Strapi, and AEM via `documentation-lookup` before using version-specific APIs.

## 2. Platform Matrix
| CMS | Deterministic Fingerprint | Where Secrets Live | Common Exposures | SEO Hooks | Performance Notes |
|---|---|---|---|---|---|
| **Umbraco** (13 / 17) | `Umbraco.Cms` in `*.csproj` | `appsettings*.json`, `user-secrets`, env vars, IIS/Azure App Settings | `/umbraco`, `/swagger`, exposed `ConnectionStrings`, dev `ModelsBuilder` mode in prod | Razor meta/canonical/OG view components, XML sitemap route, 301 middleware, Examine search | Output/response caching, Examine indexes, image cropper presets (`?width=&format=webp`), async repos |
| **Sitecore** (10.x, net48) | `Sitecore.*` in `*.csproj`/`.config`, `App_Config`, `Unicorn*.config`, Helix `src/Foundation` + `Feature\|Project` | `App_Config/*.config` patches, `web.config`, connection strings, Identity Server certs | `/sitecore/login`, `/sitecore/admin`, Unicorn sync endpoint, `debug="true"`, exposed CD vs CM roles | SXA/custom layout meta, `sitemap.xml`, `robots.txt` per site host, canonical/hreflang | HTML rendering cache, CDN/Front Door, Solr query tuning, precompiled views *(no ASP.NET Core patterns)* |
| **WordPress** | `wp-config.php` | `wp-config.php` salts/DB creds, hosting env vars | `/wp-admin`, `/wp-login.php`, `/xmlrpc.php`, REST `/wp-json/wp/v2/users`, outdated plugins | SEO plugin meta/sitemaps or custom `wp_head`, clean permalinks, canonical/OG | Trim autoloaded options, object cache, disable unused plugins, WebP, `wp-performance` / `wp-phpstan` |
| **Sanity** | `sanity.config.*` | `.env*` (`SANITY_API_*` read/write tokens — never `NEXT_PUBLIC_*` for write tokens) | Publicly embedded `/studio` without auth policy, **public vs private dataset misconfiguration** (drafts/PII in public datasets), leaked write tokens, overly permissive CORS origins, unauthenticated mutations | Next.js `generateMetadata`, GROQ-driven `sitemap.ts`/`robots.ts`, slug uniqueness + redirect docs | Edge CDN (`useCdn: true` for public reads), GROQ projections (only needed fields), Sanity image URL params (`auto=format`), ISR/webhooks |
| **Contentful** | `contentful` / `@contentful/*` in `package.json` or `Contentful.*` in `*.csproj` | `.env*` (Delivery, Preview, Management tokens — Management token server-only) | Management/Preview tokens in client bundles, draft leaks on live site, unvalidated rich-text embeds | Framework metadata routes from entry fields, canonical + locale `hreflang` mapping | CDN Delivery API vs Preview API, select minimal fields/`include` depth, ISR/tag revalidation, Images API params |
| **Strapi** | `src/api` + `@strapi/*` in `package.json` or `config/plugins.*` | `.env*` (`APP_KEYS`, `API_TOKEN_SALT`, `ADMIN_JWT_SECRET`, `JWT_SECRET`, DB URI) | `/admin`, over-open Public role permissions (`find`/`create`/`delete` without auth), exposed GraphQL/Swagger, default salts | Dynamic meta components, clean slug uniqueness, sitemap endpoint, `robots.txt` | Narrow `populate` queries (avoid `*`), DB indexes, response caching/CDN, restrict uploads & pagination limits |
| **AEM** | `ui.apps` or `ui.content` dirs | OSGi configs (env-specific Secret/Vault refs), Cloud Manager env vars | `/crx/de`, `/system/console`, `/bin/querybuilder.json` on Publish, Dispatcher filter bypasses | Page Properties meta/canonical, ACS Commons / Sling sitemap, vanity URLs + Dispatcher redirects | Dispatcher caching & invalidation, ClientLibs minification, adaptive image renditions, Sling query indexes |

## 3. Quick Safe-Edit Checklist per CMS
- **Umbraco 13 vs 17:** check `Umbraco.Cms` version first (`umbraco-version-guard`); v17 backoffice skills do **not** apply to Umbraco 13 AngularJS.
- **Sitecore:** preserve Helix layer dependencies (Feature -> Foundation, never cross-Feature); keep Unicorn/SCS diffs inspectable.
- **WordPress:** run `wp-cli` only against local/staging, never production blindly.
- **Headless (Sanity / Contentful / Strapi):** keep draft/preview tokens strictly server-side; confirm schema changes don't break existing published entries before removing fields.

## Gotchas
- **Umbraco / Sitecore behind Azure Front Door:** verify forwarded headers, allowed hosts, and backoffice route restrictions (`deployment-environments-and-edge`).
- **Sanity + Vercel:** never route Sanity CDN image URLs through Vercel `/_next/image` unless intentional — it double-optimizes and burns Vercel Hobby transforms (`performance-playbook.md`).
- **Strapi `populate=*` and AEM open `querybuilder.json`:** both cause severe performance and unintended data-exposure leaks if left unrestricted on public endpoints.
