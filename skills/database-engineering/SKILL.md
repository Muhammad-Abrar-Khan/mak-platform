---
name: database-engineering
description: >-
  Guides SQL Server, PostgreSQL and EF Core data work: schema design, indexing, query optimization, transactions and isolation, migrations, concurrency, and safe data changes. Use when designing schemas, writing or reviewing queries and migrations, or diagnosing slow or inconsistent data access.
---

# Database Engineering

- **Schema:** keys, constraints and nullability express the rules; normalize first, denormalize with evidence.
- **Indexes:** design from the query shapes (equality, range, sort); covering/INCLUDE columns; check SARGability; drop unused indexes only with evidence.
- **Queries:** parameterized always; select needed columns; page with stable ordering; avoid functions on indexed columns in predicates.
- **Transactions:** smallest scope; choose isolation deliberately (READ COMMITTED SNAPSHOT/MVCC vs SERIALIZABLE); retry on deadlock/serialization failures; idempotent writes.
- **Migrations:** expand-then-contract; avoid long locks; backfill in batches; every migration has a rollback or restore plan; never run against production from here.
- **EF Core:** migrations vs DB-first scaffold (document which the solution uses and how to regenerate); `AsNoTracking`; projections; avoid client-side evaluation; concurrency tokens.
- **SQL Server vs PostgreSQL:** name the engine; syntax, locking and index features differ.
- **Safety:** read-only exploration; synthetic data; never connect to production; never print connection strings.
Independent review: `database-reviewer`.
