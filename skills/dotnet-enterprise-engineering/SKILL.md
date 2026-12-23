---
name: dotnet-enterprise-engineering
description: >-
  Guides C#/.NET 8 and .NET 10 backend work: ASP.NET Core APIs (Minimal APIs and controllers), dependency injection, middleware, authentication and authorization, EF Core, Dapper, SQL Server and PostgreSQL, transactions, Redis, RabbitMQ, background services, caching, observability and Docker. Use for .NET backend design, implementation or review. Not for Sitecore .NET Framework 4.8 solutions.
---

# .NET Enterprise Engineering

## First, verify the stack
Read the csproj: `TargetFramework` (net8.0 / net10.0), central package versions, `Nullable`, `ImplicitUsings`. Behavior differs across versions; do not use an API you have not confirmed exists for that target. Sitecore projects are net48: use `sitecore-helix-unicorn` instead.

## Defaults
- **APIs:** match the project (controllers or Minimal APIs); do not mix without reason. Validate input at the boundary; return ProblemDetails; version public APIs.
- **DI:** constructor injection; lifetimes deliberate (no scoped service captured by a singleton); register by convention only if the solution already does.
- **Auth:** authentication and authorization are separate; policy-based authorization; check resource ownership in the handler, not only roles. See `api-security-audit`.
- **EF Core:** `AsNoTracking` for reads, projection over entity loading, no queries in loops, explicit transactions for multi-step writes, concurrency tokens for contested rows. DB-first scaffolding needs a documented regeneration step.
- **Dapper/raw SQL:** always parameterized; map explicitly; keep SQL reviewable.
- **Async:** async all the way, pass `CancellationToken`, no `.Result`/`.Wait()`, no fire-and-forget without error handling.
- **Background work:** `BackgroundService`/hosted services with scoped work per iteration, graceful shutdown, idempotent handlers.
- **Caching:** cache with a key and invalidation story; protect against stampedes; Redis only when multi-instance requires it.
- **Messaging (RabbitMQ):** idempotent consumers, dead-lettering, explicit ack, versioned contracts.
- **Observability:** structured logging (Serilog is used in these solutions), correlation ids, health checks, no sensitive data in logs.
- **Docker/deploy:** multi-stage builds, non-root, no secrets in images. Never deploy from here.

## Verification loop
`dotnet build` -> `dotnet test` -> analyzers/Sonar if configured. Report failures verbatim. An independent reviewer (csharp-reviewer) checks the diff.
