---
name: umbraco-delivery-conventions
description: >-
  Delivery conventions for Umbraco 13 (.NET 8) and Umbraco 17 (.NET 10) solutions: Common/Core/Web layering, ModelsBuilder SourceCodeManual models, composer-registered repositories, block rendering styles, Examine/IndexNow, App_Plugins, uSync, EF Core in some solutions, and IIS/Azure deployment. Use when working in any Umbraco solution, planning an upgrade, or adding content types, blocks, controllers or backoffice extensions.
---

# Umbraco Delivery Conventions

Common patterns for v13 and v17 solutions. The project in front of you wins: check before you apply one. Findings of your own solutions, if there are any, are in `references/verified-findings.md`. That file exists only on this machine (source: `local/overlay/` in the platform folder); add new ones there, never here.

## Step 0: identify the version
Read the web project's csproj: `Umbraco.Cms` version and `TargetFramework`. **v13 and v17 differ; do not mix their patterns.**

## Shared conventions
- Layout `<Prefix>.Common` (models, helpers), `<Prefix>.Core` (composer, repositories, notification handlers), `<Prefix>.Web` (host). References run Web -> Core -> Common.
- **ModelsBuilder = SourceCodeManual**, output `<Common>/Models/CMS/*.generated.cs`, **committed to git**. Never hand-edit; regenerate from the backoffice/ModelsBuilder after a content-type change and include the generated diff.
- One `IComposer` registers notification handlers and **auto-registers every class in a `.Repositories.` namespace as Scoped**. Put new repositories there; do not add duplicate registrations.
- `BaseController : RenderController` and a controller factory exist; `Program.cs` uses `CreateUmbracoBuilder().AddBackOffice().AddWebsite().AddComposers()` plus Key Vault, forwarded headers, rate limiting and Serilog.
- Search: `IExamineManager` used in repositories/slug checks; IndexNow on `ContentPublished`. No custom indexes, no `IContentFinder`.
- Block List/Block Grid render from `Views/Partials/blocklist` and `blockgrid`.
- Backoffice 2FA via Google Authenticator provider; OIDC/Entra optional.

## v13 vs v17
| | v13 | v17 |
|---|---|---|
| Framework | net8.0 | net10.0 |
| Page rendering | hijacked controllers + one ViewComponent per block | template (`page.cshtml`) + partial per block |
| Backoffice extensions | `App_Plugins` `package.manifest` (AngularJS) | `umbraco-package.json` (ES modules) |
| Boot | `app.UseUmbraco()` | `await app.BootUmbracoAsync()` first |
| Forwarded headers | `KnownNetworks` | `KnownIPNetworks` |
Follow the style already used in the solution you are editing.

## Data, deploy, tests
- Custom data: either **EF Core DB-first** (scaffold, then re-paste `OnConfiguring`) or Umbraco scope/NPoco only. Do not mix them.
- uSync and Umbraco Cloud files exist only in some solutions: look before planning a content-type change.
- Deploy: usually GitHub Actions with a self-hosted runner to IIS, or Azure Pipelines. Never deploy from here.
- Tests are often missing. Add tests with new logic.

## Hygiene findings to respect and report
Look for tracked login notes, database backups and scripts with connection strings; secrets belong in gitignored `appsettings*.json` or a vault. Never print or commit them.

## Content-type changes
State the migration path first (uSync or Umbraco Cloud workflow, or manual backoffice + generated models), then update models, views and tests together. Upgrade 13 -> 17 is a planned project, not a drive-by.
Pair with `cms-content-modeling`. Official Umbraco AI tooling (Developer MCP, backoffice skills) is trial-only and local-dev-only, never production.
