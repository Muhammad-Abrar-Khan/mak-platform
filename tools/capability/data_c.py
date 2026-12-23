# -*- coding: utf-8 -*-
"""Capability taxonomy, part C: domains 12-15. See data_a.py for the contract."""
from data_a import S

DOMAINS_C = [
 dict(id="12", name="Data, Analytics & Machine Learning", tier="P1", specs=[
  S("Business Intelligence & Dashboards", "KPIs; semantic models; dashboards; storytelling with data", "Power BI, Looker Studio", "natural-language BI; AI chart drafts", "single source of truth", "KPI dashboard", "decision usage", []),
  S("Data Engineering (ETL/ELT, pipelines, warehousing)", "ingestion; transformation; orchestration; modeling", "dbt, Airflow, ADF", "AI pipeline authoring with review", "tested, idempotent pipelines", "ELT pipeline", "freshness; failure rate", rel=["database-engineering"]),
  S("SQL Analytics & Data Modeling", "star schema; window functions; query tuning", "SQL Server, PostgreSQL", "AI SQL drafting and tuning", "correct, performant queries", "analytics model and queries", "query time; correctness", rel=["database-engineering", "postgres-patterns"], rub=["sql", "postgresql-dba"]),
  S("Web & Marketing Analytics", "events; attribution; funnels; consent", "GA4, GTM", "AI tracking-plan review", "consent-aware", "tracking plan and dashboard", "data accuracy", ded=["conversion-tracking"]),
  S("Statistics & Predictive Analytics", "distributions; inference; experiments; forecasting", "Python, R", "AI-assisted analysis with human validation", "valid methodology", "forecast or A/B analysis", "calibration; error", rel=["inventory-demand-planning"]),
  S("Machine Learning, Deep Learning, NLP, Vision", "features; training; evaluation; overfitting", "scikit-learn, PyTorch", "AutoML and AI assistants", "held-out evaluation", "baseline model", "metric vs baseline", []),
  S("MLOps & Model Serving", "versioning; monitoring; drift; inference", "MLflow", "AI monitoring", "reproducible training", "model deployment", "drift; latency", rub=["inference-engineering"]),
  S("Data Governance & Privacy", "classification; retention; consent; masking", "catalogs", "AI classification suggestions", "documented ownership", "data classification", "policy compliance", rules=["data-governance", "privacy-and-secrets"]),
 ]),
 dict(id="13", name="AI Engineering & Automation", tier="P0", specs=[
  S("LLM Fundamentals, Prompt & Context Engineering", "tokens; context windows; prompting; progressive disclosure", "Claude, Gemini", "context budgeting and compaction", "measured context cost", "prompt/context design", "output quality; tokens", rel=["context-budget", "strategic-compact", "token-budget-advisor"], rub=["ai-engineer"]),
  S("RAG, Embeddings & Vector Search", "chunking; embeddings; hybrid search; reranking", "pgvector, Elasticsearch", "AI retrieval pipelines", "evaluated retrieval", "RAG prototype", "answer accuracy", rub=["ai-engineer", "elasticsearch"]),
  S("Agents & Agentic Workflows", "planning; tool use; multi-agent; independent review; loops", "Claude Code, Antigravity", "router plus 16 agents and workflow skills", "independent verification; bounded loops", "feature-delivery workflow", "defects escaped; rework", ded=["work-router", "feature-delivery", "bugfix-and-debugging", "planner", "principal-architect", "code-explorer"], rub=["ai-agents"]),
  S("Tool Calling & MCP", "tool schemas; MCP servers; least privilege; token cost", "MCP", "MCP policy: few servers, CLI preferred", "reviewed servers only", "MCP selection and review", "context overhead; incidents", rel=["work-router"]),
  S("Evals, Guardrails & AI Security", "evaluation sets; red-teaming prompts; prompt injection defence", "eval harnesses", "AI evals (not installed)", "reviewed third-party skills", "agent evaluation", "regression rate", rules=["security-first"]),
  S("Workflow Automation (scheduling, n8n, scripts)", "triggers; approvals; failure handling; idempotency", "Claude /schedule and /loop, Antigravity automation, n8n", "design-first automation; outward actions need approval", "approval for posting/sending/spending", "scheduled report automation", "success rate", rel=["work-router"], rules=["external-actions"]),
  S("AI-Assisted Software Development", "spec-first; TDD; review loops; verification", "Claude Code", "workflows with independent review", "author never approves own change", "AI-assisted feature with review", "escaped defects", ded=["verification-loop", "independent-code-review", "tdd-workflow"], rub=["vibe-coding"]),
  S("Research Automation", "source gathering; verification; synthesis", "web search, MCP", "agent research with citations", "sources cited", "evidence-based report", "citation accuracy", ded=["research-ops", "deep-research"], rules=["external-actions"]),
  S("Inference Engineering & Fine-tuning", "serving; quantisation; batching; fine-tuning", "vLLM", "AI profiling", "measured latency/cost", "inference optimisation", "throughput; cost", rub=["inference-engineering"]),
 ]),
 dict(id="14", name="Project & Delivery Management", tier="P2", specs=[
  S("Planning & Task Decomposition", "scope; dependencies; acceptance criteria; risks", "Jira, Linear", "AI plan drafting", "testable steps", "implementation plan", "plan accuracy", ded=["planner", "feature-delivery"]),
  S("Agile, Scrum & Kanban", "ceremonies; backlog; velocity; WIP limits", "Jira, Azure Boards", "AI backlog grooming", "team agreements", "sprint plan", "predictability", []),
  S("Estimation & Budgeting", "sizing; ranges; capacity; cost", "spreadsheets", "AI estimate sanity checks", "ranges not points", "estimate with assumptions", "estimate error", []),
  S("Stakeholder & Change Management", "communication plans; expectations; change control", "docs", "AI status summaries", "transparent reporting", "status report", "stakeholder satisfaction", []),
  S("Release & Delivery Governance", "readiness; rollback; sign-off", "pipelines", "automated readiness report", "owner approves deploys", "release readiness", "failed releases", ded=["release-readiness"]),
  S("Documentation & Handover", "ADRs; repo maps; runbooks", "Markdown", "AI documentation drafts", "accurate and current", "handover pack", "onboarding time", ded=["doc-coauthoring", "architecture-decision-records", "repository-onboarding"]),
  S("Technical Leadership & Enterprise Architecture", "standards; reviews; technology strategy", "ADRs", "AI option analysis", "justified decisions", "architecture review", "rework", rel=["principal-architect", "independent-code-review"], rub=["software-architect", "forward-deployed-engineer"]),
 ]),
 dict(id="15", name="IT & Enterprise Operations", tier="P2", specs=[
  S("IT Support & Helpdesk", "ticketing; triage; knowledge base", "ServiceNow", "AI ticket triage", "SLA tracking", "KB article set", "time to resolution", []),
  S("Systems Administration", "users; patching; backups; scripting", "PowerShell, Linux", "AI script review", "least privilege", "admin runbook", "uptime", rub=["linux", "shell-bash"]),
  S("Networking & Connectivity", "TCP/IP; DNS; VPN; firewalls", "Wireshark", "AI log triage", "documented topology", "connectivity troubleshooting", "incident time", rub=["network-engineer"]),
  S("IT Governance & Policies", "policies; audits; asset management", "GRC tools", "AI policy drafting", "audit-ready", "policy set", "audit findings", rules=["data-governance"]),
  S("Enterprise CMS Platform Operations (IIS, Umbraco, Sitecore hosting)", "environments; deployments; config layering; backups", "IIS, Azure", "AI runbook drafting", "per-environment config outside repo", "environment runbook", "environment-only incidents", rel=["deployment-environments-and-edge", "sitecore-helix-unicorn", "umbraco-delivery-conventions"]),
 ]),
]
