---
name: sitecore-helix-unicorn
description: >-
  Conventions for Sitecore 10.x solutions on .NET Framework 4.8: Helix with Unicorn, or Sitecore Content Serialization (SCS) with JSS React frontends and a separate .NET API. Covers Helix layering, serialization, config patches, Sitecore DI, gulp build, and CI. Use for any work in a Sitecore solution; never apply modern ASP.NET Core practices to its net48 code.
---

# Sitecore: Helix, Unicorn and SCS

Identify the solution first: `Sitecore.Kernel` version in the project files, and Unicorn (`Unicorn.config`, `*.yml` items) or SCS (`sitecore.json`, `*.module.json`). Findings of your own solutions, if there are any, are in `references/verified-findings.md`. That file exists only on this machine (source: `local/overlay/` in the platform folder); add new ones there, never here.

## Hard constraints
- Sitecore code compiles to **net48** against System.Web MVC (`Sitecore.Mvc`, `SitecoreController`). No `Program.cs`, `appsettings`, `IOptions`, minimal APIs or middleware. Pipelines and `App_Config` patch files take their place.
- DI is Sitecore's container: `IServicesConfigurator` wired by a config patch; many solutions register classes marked `[Service]` and controllers under `*.Feature.*` by assembly scan.
- Do not upgrade Sitecore packages individually; versions must match the platform, and a mix can be deliberate.
- A modern ASP.NET Core API beside the solution is a separate application. Sitecore modules must not reference it.

## Unicorn solutions
- Typical layout `src/<Layer>/<Module>/code/<Prefix>.<Layer>.<Module>.csproj` with legacy csproj and packages.config; Helix is often followed loosely.
- Items are committed as yml; predicates are in `*.Serialization.config` under `App_Config/Include`; remote sync through `Sync.ps1`. `sourceFolder` is machine-specific and overridden at deploy time.
- Patches: `patch:before/after` files under `App_Config/Include/<Layer>` and late-load folders such as `zzz.CustomConfig`. Per-environment values usually arrive at deploy time.
- Build is often gulp (Habitat-derived); check that its config is not stale.

## SCS solutions
- SDK-style net48 projects with central package versions; one publish project; modules per brand or feature.
- `sitecore.json` + `*.module.json`; items can be deployed as resource items (`dotnet sitecore itemres create`) in `App_Data/items`. Never edit serialized items on servers.
- Frontends: JSS React apps with their own build. Match the installed `@sitecore-jss` and React versions.

## Working rules
- Match the module/namespace scheme and where predicates/config live; add serialization predicates and config patches together with the code.
- Build with the solution's tooling; state what cannot be verified without a running Sitecore instance.
- Report, never echo: committed connection strings in pipeline files, `*.deploysecret.config`, `Unicorn.zSharedSecret.config`, key files, licensed zips and dlls.
