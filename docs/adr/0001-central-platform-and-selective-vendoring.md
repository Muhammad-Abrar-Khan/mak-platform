# ADR 0001: Central platform, selective vendoring, no installers

Status: accepted. Context: two AI hosts, many third-party skill ecosystems with hooks, telemetry and always-on context. Decision: one local repo is canonical; sync renders per host; external components are vendored from pinned commits only after static review; installers, hooks and daemons of external projects are not run. Consequences: more manual review, far lower runtime surface and token overhead; updates are deliberate.
