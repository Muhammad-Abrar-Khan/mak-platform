---
name: backend-performance
description: >-
  Finds and prioritizes backend performance problems with measurement first: N+1 queries, missing indexes, unbounded queries, sync-over-async, allocations, caching, connection pooling and slow endpoints. Use when latency, throughput or database load is a concern or before optimizing.
---

# Backend Performance

**Measure first.** Name the metric (p95 latency, throughput, DB time, allocations), the workload, and the baseline. No change without a before/after.

## Triage order
1. Database: execution plans, missing/unused indexes, N+1, over-fetching, unbounded result sets, lock contention, connection pool exhaustion.
2. I/O: chatty calls, sequential awaits that could be parallel, missing timeouts, no retry/backoff discipline.
3. Caching: what is safe to cache, key design, invalidation, stampede protection, Redis vs in-memory.
4. CPU/memory: sync-over-async thread starvation, large allocations, LOH pressure, serialization cost, logging volume.
5. Web: compression, HTTP caching headers, payload size; front end: bundle size, render-blocking, image weight, Core Web Vitals.

## Tools (use what the project has)
`dotnet-counters`/`dotnet-trace`, EF Core logging, SQL Server Query Store or execution plans, PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`, Application Insights, k6 for load (only against your own test environment).

## Output
Ranked findings: evidence, expected impact, effort, risk, and how to verify the gain. Skip speculative micro-optimizations. Never load-test client or production systems.
