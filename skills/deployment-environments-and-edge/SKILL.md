---
name: deployment-environments-and-edge
description: >-
  Checklist and troubleshooting guide for environment and edge-layer differences when a site moves between local, UAT and production: Azure Front Door or other CDN/WAF in front of IIS or Azure, forwarded headers, allowed hosts, canonical and robots per host, CORS, CSP, cookies, OIDC redirect URIs, reCAPTCHA domains, backoffice exposure, per-environment URLs and config. Use when something works locally but not on UAT/prod, when adding a new domain or environment, before go-live, or when assessing server exposure.
---

# Deployment Environments and Edge

Rule: **never assume the request that reaches the app is the request the user made.** Behind Front Door/CDN/WAF the app sees the proxy's IP, scheme and host. The list is general practice; verify each point per project.

## First questions (ask or find out, never guess)
1. What sits in front of the app? (Azure Front Door, Cloudflare, WAF, load balancer, none) and which hostnames are public vs origin?
2. List environments and their exact base URLs (local, dev, UAT, prod, any preview). Where is each configured (appsettings per env, Key Vault, portal settings)?
3. Who deploys, how (self-hosted runner to IIS, Azure Pipelines, Umbraco Cloud git) and what is excluded from the copy (appsettings, media)? Agents never deploy.

## Edge checklist
- **Forwarded headers:** `X-Forwarded-For/Host/Proto` must be trusted only from the proxy (KnownNetworks/KnownProxies or validate `X-Azure-FDID`). An open trust makes client IP, host and scheme spoofable, which breaks rate limiting and reset-link URLs.
- **Rate limiting:** key on the real client IP only if the header is trustworthy; never whitelist login endpoints (a whitelisted `/umbraco/*` is a common mistake).
- **Allowed hosts:** keep an explicit list per environment (for example an `AllowedCustomHosts` setting); an unknown host should get 400. Include the public host and any origin host health checks use.
- **Absolute URLs:** set the application URL explicitly (Umbraco `UmbracoApplicationUrl`) so emails, sitemaps and redirects use the public host, not the origin.
- **SEO per host:** generate `robots.txt` per host (non-production = `Disallow: /`); canonical and hreflang from the public host; `noindex` pages excluded from the sitemap; sitemap namespaces must be `http://www.sitemaps.org/schemas/sitemap/0.9`.
- **CORS / CSP / form-action / frame-src:** list each environment's origins; remove `http://` origins in production; CSP needs `base-uri`, `object-src 'none'`, `frame-ancestors`; avoid `unsafe-inline/eval` (plan nonces; inventory inline scripts first).
- **Cookies:** `Secure` + `HttpOnly`; `SameSite` as strict as flows allow (OIDC/login redirects may need Lax/None); check behind TLS offload that the app knows the scheme is https.
- **Auth:** OIDC redirect URIs registered per environment; restrict tenant (not `common`), require assignment, deny local login in production; enforce 2FA server-side, not only in client JS.
- **Bot protection:** reCAPTCHA keys/allowed domains per environment; verify `action` and `hostname` server-side.
- **Backoffice/admin exposure:** restrict `/umbraco`, `/wp-admin`, Sitecore `/sitecore` by IP or private network at the edge; headers middleware must not skip admin paths blindly.
- **Static/media:** serve user-uploaded SVG sandboxed; `nosniff` everywhere; cache and purge rules at the CDN for HTML vs assets; large media optimized and sized.
- **Secrets/config:** per-environment settings live outside the repo (Key Vault/env); never copy dev settings or login files to the server; CI deploys must exclude them (verify the exclude pattern really matches).
- **TLS/HSTS:** `preload` is hard to undo; confirm all subdomains support https first.
- **Runtime patching:** the server's hosting bundle/runtime patch level matters for framework advisories, not only NuGet packages.

## Symptom -> likely cause
| Symptom | Check first |
|---|---|
| 400 "Invalid host header" | public host missing from allowed hosts; proxy not sending expected host |
| Redirect loop or mixed content | scheme not forwarded (`X-Forwarded-Proto`), HTTPS redirect at both edge and app |
| Wrong canonical/sitemap URLs | application URL not set; host taken from origin |
| CORS or CSP errors only on UAT/prod | environment origin missing from lists |
| Login works locally, fails on prod | OIDC redirect URI, cookie `Secure/SameSite`, forwarded scheme |
| Rate limit blocks everyone or nobody | all traffic shows one proxy IP, or header spoofable |
| Form submits fail on one domain | reCAPTCHA domain/key mismatch, form-action CSP |
| Old content after deploy | CDN cache not purged; asset version not bumped |

Report as: environment, finding, evidence (file:line or config key name, never values), fix, who must act (infrastructure owner vs developer).
