# Capability map (generated)

Generated 2026-12-23 17:04 by `tools/build-capability-map.py`. Coverage is computed from real platform components; taxonomy text is curated and unverified against external standards.

**164 specializations in 15 domains: 56 covered, 65 partial, 43 gaps. Weighted coverage 54%** (covered=1, partial=0.5, gap=0). Platform: 82 skills/workflows, 17 agents, 50 rubric files, 7 rules; plus 0 user-installed host skills (marked *: e.g. HyperFrames family, not managed by the platform).

## 01 Business & Strategy  (owner priority P1; 83%: 4 covered / 2 partial / 0 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Business Analysis | partial | - | feature-delivery, doc-coauthoring, planner | AI drafts BRD/user stories from meeting notes; traceability checks |
| Product Management & Strategy | partial | - | market-research, architecture-decision-records | AI-assisted discovery synthesis and PRD drafting |
| Market & Competitive Research | COVERED | market-research, research-ops | deep-research | agent-led research with cited sources |
| Import/Export, Customs & Logistics | COVERED | customs-trade-compliance, logistics-exception-management | - | AI-assisted document prep and exception triage (human verifies) |
| Inventory & Demand Planning | COVERED | inventory-demand-planning | - | AI forecasting with human override |
| Proposals & Business Documents | COVERED | doc-coauthoring, theme-factory | - | co-authoring workflow with reader test |

Fill plan: write business-analysis/product skills or adopt ECC product-lens/product-capability after review

## 02 Marketing & Growth  (owner priority P0; 61%: 8 covered / 7 partial / 4 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Traditional SEO | COVERED | seo, seo-audit | rubric:seo | AI-assisted audits and keyword clustering |
| Technical SEO | COVERED | seo, seo-audit, web-qa | deployment-environments-and-edge | automated crawl and diff (web-qa) |
| Local SEO | partial | - | seo | AI review replies and citation audits |
| E-commerce SEO | partial | - | seo, schema | programmatic product copy |
| International SEO | partial | - | web-qa, deployment-environments-and-edge, seo | automated hreflang validation (web-qa compare) |
| Semantic SEO | partial | - | seo, content-engine | AI topic maps and entity extraction |
| Programmatic SEO | COVERED | programmatic-seo | schema | AI-generated page data with QA |
| Structured Data / Schema | COVERED | schema | - | AI schema generation with validation |
| AEO / GEO / LLMO (AI search) | partial | - | seo, content-engine | AI visibility audits (definitions not standardised) |
| Social SEO | partial | - | content-engine | AI caption and keyword suggestions |
| App Store Optimization | **GAP** | - | - | AI listing tests |
| PPC / Paid Search | **GAP** | - | - | AI ad copy and bid suggestions (human approves spend) |
| Paid Social | **GAP** | - | - | AI creative variants |
| Conversion Rate Optimization | COVERED | cro | - | AI hypothesis generation |
| Growth Marketing | partial | - | market-research, content-engine | AI experiment ideation |
| Email Marketing | COVERED | emails | - | AI sequences (sending needs owner approval) |
| Marketing Analytics & Tracking | COVERED | conversion-tracking | - | AI tracking-plan checks |
| Affiliate & Influencer Marketing | **GAP** | - | - | AI outreach drafts (owner sends) |
| Social Media Content & Calendar | COVERED | content-engine | - | AI drafts per platform; owner posts |

Fill plan: vendor more reviewed marketingskills (ai-seo, analytics, content-strategy, ads); local/AEO/GEO knowledge skill

## 03 Content & Communication  (owner priority P0; 77%: 6 covered / 5 partial / 0 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Content Strategy & Research | partial | - | content-engine, market-research | AI research and calendar drafts |
| Copywriting (conversion) | COVERED | copywriting, copy-editing | - | AI drafts with human edit |
| SEO Content Writing | COVERED | article-writing, seo | - | AI outlines and drafts |
| Technical Writing & Documentation | COVERED | doc-coauthoring, architecture-decision-records | - | AI drafts verified by engineer |
| UX Writing & Microcopy | partial | - | copywriting | AI microcopy variants |
| Scriptwriting & Storytelling | partial | - | content-engine, article-writing | AI script drafts |
| Brand Voice | COVERED | brand-voice | - | voice profile from real samples |
| Research Writing & Literature Review | COVERED | scientific-thinking-literature-review, research-ops | rule:external-actions | AI-assisted screening with human verification |
| Editorial QA & Fact-Checking | partial | - | research-ops, copy-editing, rule:external-actions | AI flags claims to verify |
| Case Studies, Whitepapers, Newsletters | partial | - | article-writing, emails | AI drafts from client facts |
| Content Repurposing | COVERED | content-engine | - | AI repurposing pipeline |

Fill plan: technical/UX writing and editorial-QA knowledge skills; marketingskills content-strategy

## 04 Graphic & Visual Design  (owner priority P0; 25%: 1 covered / 4 partial / 7 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Graphic Design Fundamentals | partial | - | frontend-design, theme-factory | AI moodboards and layout variants |
| Logo Design | **GAP** | - | - | AI concept exploration |
| Brand Identity & Guidelines | partial | - | theme-factory, brand-voice | AI guideline drafting |
| Typography | **GAP** | - | - | AI pairing suggestions |
| Color Theory | partial | - | theme-factory, accessibility | AI palette generation with contrast check |
| Layout & Grid Systems | partial | - | frontend-design | AI layout suggestions |
| Illustration & Icons | **GAP** | - | - | AI illustration assets (licence check) |
| Packaging & Print Design | **GAP** | - | - | AI mockups; human prepress check |
| Infographics & Data Visualisation | **GAP** | - | - | AI chart drafts |
| Photo Editing & Product Photography | **GAP** | - | - | AI background removal and enhancement |
| 3D Design & Rendering | **GAP** | - | - | AI-assisted textures |
| Design Systems | COVERED | figma-to-component | rubric:design-system | design-to-code sync |

Fill plan: design-fundamentals knowledge skill (brand, type, colour, layout, packaging, photo) tied to Figma; Anthropic canvas-design (fonts) on demand

## 05 Video, Audio & Motion  (owner priority P0; 14%: 1 covered / 1 partial / 9 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Cinematography (camera, framing) | **GAP** | - | - | AI shot lists and storyboards |
| Lighting | **GAP** | - | - | AI lighting plans from references |
| Video Editing Craft | **GAP** | - | - | AI rough cuts and transcript editing |
| Colour Correction & Grading | **GAP** | - | - | AI auto-grade with human review |
| Motion Graphics & Animation | **GAP** | - | - | AI-assisted motion templates |
| Programmatic / HTML Video | **GAP** | - | - | scripted video generation |
| Presentations & Live Decks | COVERED | theme-factory | - | AI deck generation |
| Sound Design & Audio | **GAP** | - | - | AI voiceover and cleanup (external services) |
| Subtitles & Transcription | **GAP** | - | - | AI transcription and translation |
| VFX & Compositing | **GAP** | - | - | AI rotoscoping/cutouts |
| Storyboarding & Pre-production | partial | - | content-engine | AI storyboards |

Fill plan: video-craft knowledge skill (camera, lighting, editing, grading, sound) feeding HyperFrames; ECC video-editing (FFmpeg) after review

## 06 UI/UX & Product Design  (owner priority P1; 35%: 2 covered / 3 partial / 5 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| User Research | **GAP** | - | - | AI transcription and theme synthesis |
| Personas, JTBD & Journey Mapping | **GAP** | - | - | AI persona drafts from research |
| Information Architecture & User Flows | **GAP** | - | - | AI IA suggestions |
| Wireframing & Prototyping | partial | - | figma-to-component | AI wireframes from prompts |
| Usability Testing & Heuristic Evaluation | partial | - | web-qa, webapp-testing | AI-assisted analysis; automated checks |
| Accessibility (WCAG) | COVERED | accessibility, a11y-architect, web-qa | - | automated checks plus manual review |
| UI Visual Design | partial | - | frontend-design, theme-factory | AI UI generation with design-system constraints |
| Design Tokens & Design-to-Code | COVERED | figma-to-component | rubric:design-system, rubric:ux-design, rubric:product-design | design-to-code agents |
| Interaction & Micro-interactions | **GAP** | - | - | AI motion specs |
| Conversational & AI Interface Design | **GAP** | - | - | AI conversation design |

Fill plan: UX-research skill set (research, personas/JTBD, IA, usability testing) as knowledge skills

## 07 Frontend Engineering  (owner priority P0; 43%: 4 covered / 5 partial / 6 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| HTML & Semantic Markup | partial | - | accessibility, rubric:html | AI semantic cleanup |
| CSS & Layout | partial | - | frontend-design, rubric:css | AI CSS refactors |
| JavaScript & TypeScript | COVERED | typescript-reviewer | nextjs-typescript-engineering, rubric:javascript, rubric:typescript | AI-assisted typing and refactors |
| React & Next.js | COVERED | nextjs-typescript-engineering, typescript-reviewer | rubric:react, rubric:nextjs | AI scaffolding with review |
| Angular | partial | - | rubric:angular | AI migration helpers |
| State Management | partial | - | nextjs-typescript-engineering | AI state-flow review |
| Frontend Performance | partial | - | web-qa, seo, rubric:frontend-performance-best-practices | automated audits (web-qa) |
| Browser Engineering | **GAP** | - | - | AI explanation/debug |
| Animation (CSS, GSAP, Framer Motion) | **GAP** | - | - | AI animation snippets |
| 3D Web (Three.js, WebGL, WebGPU, shaders) | **GAP** | - | - | AI shader/scene help |
| Data Visualisation (D3, Canvas, SVG) | **GAP** | - | - | AI chart code |
| Frontend Testing | COVERED | e2e-testing, webapp-testing, web-qa | - | AI test generation |
| PWA & Offline | **GAP** | - | - | AI SW review |
| Mobile (React Native, Expo) | **GAP** | - | - | AI scaffolding |
| CMS Frontend (WordPress blocks/themes, Umbraco backoffice) | COVERED | wp-block-development, wp-block-themes, umbraco-backoffice, umbraco-dashboard, umbraco-property-editor-ui | - | AI scaffolding with triage |

Fill plan: 3D/animation skill (Three.js, GSAP) from a reviewed repo or written knowledge skill; Vercel react-best-practices after licence check

## 08 Backend Engineering  (owner priority P0; 77%: 7 covered / 6 partial / 0 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| C# / .NET & ASP.NET Core | COVERED | dotnet-enterprise-engineering, dotnet-patterns, csharp-testing, csharp-reviewer, dotnet-backend-architect | rubric:aspnet-core | AI scaffolding plus independent review |
| API Engineering (REST) | COVERED | api-design, api-security-audit | - | AI contract drafting |
| GraphQL & gRPC | partial | - | rubric:graphql | AI schema review |
| Databases (SQL/NoSQL, indexing, transactions) | COVERED | database-engineering, postgres-patterns, database-migrations, database-reviewer | rubric:sql, rubric:postgresql-dba, rubric:mongodb | AI query review |
| Architecture (Clean, Hexagonal, DDD, CQRS) | COVERED | principal-architect, architecture-decision-records | rubric:software-design-architecture, rubric:software-architect | AI ADR drafting |
| Distributed Systems & Messaging | partial | - | dotnet-enterprise-engineering, rubric:system-design | AI failure-mode review |
| Caching (Redis) | partial | - | backend-performance, rubric:redis | AI cache review |
| Authentication & Authorization | COVERED | api-security-audit, security-reviewer | - | AI authz review |
| Backend Performance | COVERED | backend-performance, performance-reviewer | rubric:backend-performance-best-practices | AI hot-path analysis |
| Reliability & Resilience | partial | - | dotnet-enterprise-engineering | AI resilience review |
| Integrations & Webhooks | partial | - | api-design | AI client generation |
| CMS Backends (Umbraco, Sitecore, WordPress) | COVERED | umbraco-delivery-conventions, sitecore-helix-unicorn, umbraco-specialist, sitecore-specialist, wp-plugin-development, wp-rest-api, cms-content-modeling | - | AI conventions-aware scaffolding |
| Python / Node / Java / Go | partial | - | rubric:python, rubric:django, rubric:nodejs, rubric:backend, rubric:full-stack | AI scaffolding |

Fill plan: DDD/CQRS/messaging knowledge skills; only if a project needs them

## 09 QA & Software Testing  (owner priority P0; 77%: 8 covered / 4 partial / 1 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Test Design & Manual/Exploratory Testing | COVERED | qa-tdd-engineer | rubric:qa | AI test-case generation from requirements |
| Unit Testing & TDD | COVERED | tdd-workflow, csharp-testing | - | AI test drafts |
| Integration & API Testing | partial | - | e2e-testing, api-design | AI API test generation |
| End-to-End & UI Automation | COVERED | e2e-testing, webapp-testing, web-qa | - | AI test authoring and self-healing |
| Smoke & Regression Testing | COVERED | web-qa, qa-smoke-and-compare, web-qa-tester | - | automated crawl and diff |
| Visual Regression | COVERED | web-qa | - | automated pixel diffs |
| Accessibility Testing | COVERED | web-qa, accessibility | - | automated axe in crawl |
| Performance, Load & Stress Testing | partial | - | backend-performance | AI scenario generation |
| Security Testing | COVERED | security-gate, security-assessment | - | automated gate |
| Compatibility (browsers, devices, viewports) | partial | - | web-qa | automated viewport runs |
| Code Review & Verification | COVERED | independent-code-review, verification-loop, csharp-reviewer, typescript-reviewer, silent-failure-hunter | rubric:code-review | independent reviewer agents |
| Contract, Mutation & Chaos Testing | **GAP** | - | - | AI mutant triage |
| Test Data Management | partial | - | rule:data-governance | AI synthetic data |

Fill plan: load-testing (k6) skill, contract/mutation testing on demand

## 10 Cybersecurity  (owner priority P0; 61%: 6 covered / 5 partial / 3 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Application Security & Secure Coding | COVERED | security-assessment, api-security-audit, security-reviewer | rubric:cyber-security, rule:security-first | AI-assisted review plus scanners |
| Web Security (XSS, CSRF, SSRF, injection) | COVERED | security-gate, api-security-audit | - | automated local DAST |
| API Security | COVERED | api-security-audit | rubric:API Security Best Practices | AI authz review |
| DevSecOps & Supply Chain | COVERED | devsecops, security-gate | rubric:devsecops | pipeline gate automation |
| Secrets Management | COVERED | security-gate | rule:privacy-and-secrets | automated scanning |
| Edge & Hardening (headers, CSP, WAF, CDN) | COVERED | deployment-environments-and-edge, web-qa | - | automated header audit (web-qa) |
| Threat Modeling | partial | - | security-assessment | AI-assisted threat enumeration |
| Identity Security (IAM, MFA, SSO, OIDC) | partial | - | api-security-audit, deployment-environments-and-edge | AI config review |
| Cryptography | **GAP** | - | - | AI misuse detection |
| Cloud Security | partial | - | rubric:aws-best-practices | AI config review |
| Network Security | partial | - | rubric:network-engineer, rubric:cyber-security | AI log triage |
| Penetration Testing / Red Team (authorised only) | **GAP** | - | - | AI-assisted analysis within scope |
| SOC, Incident Response & Forensics | **GAP** | - | - | AI alert triage |
| Governance & Compliance (ISO 27001, GDPR) | partial | - | rule:data-governance | AI control mapping |

Fill plan: incident-response/cloud-security/crypto knowledge skills (defensive only); governance checklists

## 11 DevOps, Cloud & Infrastructure  (owner priority P1; 50%: 2 covered / 7 partial / 2 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Linux, Networking, DNS & HTTP | partial | - | rubric:linux, rubric:network-engineer, rubric:shell-bash | AI command explanation |
| Containers (Docker, Kubernetes) | partial | - | rubric:docker, rubric:kubernetes | AI Dockerfile review |
| CI/CD Pipelines | partial | - | devsecops, release-readiness | AI pipeline authoring |
| Infrastructure as Code | partial | - | rubric:terraform | AI plan review |
| Cloud Platforms (Azure, AWS, GCP, Cloudflare) | partial | - | rubric:aws, rubric:aws-best-practices, rubric:cloudflare | AI architecture review |
| Environments, CDN & Reverse Proxy | COVERED | deployment-environments-and-edge, web-qa | - | automated environment diff (web-qa compare) |
| Release Management | COVERED | release-readiness | - | automated readiness report |
| Monitoring, Observability & SRE | partial | - | dotnet-enterprise-engineering | AI incident analysis |
| Backup, DR & High Availability | **GAP** | - | - | AI runbook drafting |
| Git & Repository Workflow | partial | - | repository-onboarding, rubric:git-github, rule:global-git-safety | AI PR summaries (owner commits) |
| FinOps | **GAP** | - | - | AI cost anomaly review |

Fill plan: Azure/Terraform/monitoring skills; Docker patterns (ECC) on demand

## 12 Data, Analytics & Machine Learning  (owner priority P1; 44%: 1 covered / 5 partial / 2 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Business Intelligence & Dashboards | **GAP** | - | - | natural-language BI; AI chart drafts |
| Data Engineering (ETL/ELT, pipelines, warehousing) | partial | - | database-engineering | AI pipeline authoring with review |
| SQL Analytics & Data Modeling | partial | - | database-engineering, postgres-patterns, rubric:sql, rubric:postgresql-dba | AI SQL drafting and tuning |
| Web & Marketing Analytics | COVERED | conversion-tracking | - | AI tracking-plan review |
| Statistics & Predictive Analytics | partial | - | inventory-demand-planning | AI-assisted analysis with human validation |
| Machine Learning, Deep Learning, NLP, Vision | **GAP** | - | - | AutoML and AI assistants |
| MLOps & Model Serving | partial | - | rubric:inference-engineering | AI monitoring |
| Data Governance & Privacy | partial | - | rule:data-governance, rule:privacy-and-secrets | AI classification suggestions |

Fill plan: analytics/data skills on demand (BI, ETL, ML) after the owner confirms priorities

## 13 AI Engineering & Automation  (owner priority P0; 67%: 3 covered / 6 partial / 0 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| LLM Fundamentals, Prompt & Context Engineering | partial | - | context-budget, strategic-compact, token-budget-advisor, rubric:ai-engineer | context budgeting and compaction |
| RAG, Embeddings & Vector Search | partial | - | rubric:ai-engineer, rubric:elasticsearch | AI retrieval pipelines |
| Agents & Agentic Workflows | COVERED | work-router, feature-delivery, bugfix-and-debugging, planner, principal-architect, code-explorer | rubric:ai-agents | router plus 16 agents and workflow skills |
| Tool Calling & MCP | partial | - | work-router | MCP policy: few servers, CLI preferred |
| Evals, Guardrails & AI Security | partial | - | rule:security-first | AI evals (not installed) |
| Workflow Automation (scheduling, n8n, scripts) | partial | - | work-router, rule:external-actions | design-first automation; outward actions need approval |
| AI-Assisted Software Development | COVERED | verification-loop, independent-code-review, tdd-workflow | rubric:vibe-coding | workflows with independent review |
| Research Automation | COVERED | research-ops, deep-research | rule:external-actions | agent research with citations |
| Inference Engineering & Fine-tuning | partial | - | rubric:inference-engineering | AI profiling |

Fill plan: evals and RAG skills; n8n skills only if n8n is adopted

## 14 Project & Delivery Management  (owner priority P2; 50%: 3 covered / 1 partial / 3 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| Planning & Task Decomposition | COVERED | planner, feature-delivery | - | AI plan drafting |
| Agile, Scrum & Kanban | **GAP** | - | - | AI backlog grooming |
| Estimation & Budgeting | **GAP** | - | - | AI estimate sanity checks |
| Stakeholder & Change Management | **GAP** | - | - | AI status summaries |
| Release & Delivery Governance | COVERED | release-readiness | - | automated readiness report |
| Documentation & Handover | COVERED | doc-coauthoring, architecture-decision-records, repository-onboarding | - | AI documentation drafts |
| Technical Leadership & Enterprise Architecture | partial | - | principal-architect, independent-code-review, rubric:software-architect, rubric:forward-deployed-engineer | AI option analysis |

Fill plan: agile/estimation knowledge skills (low priority)

## 15 IT & Enterprise Operations  (owner priority P2; 40%: 0 covered / 4 partial / 1 gap)

| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |
|---|---|---|---|---|
| IT Support & Helpdesk | **GAP** | - | - | AI ticket triage |
| Systems Administration | partial | - | rubric:linux, rubric:shell-bash | AI script review |
| Networking & Connectivity | partial | - | rubric:network-engineer | AI log triage |
| IT Governance & Policies | partial | - | rule:data-governance | AI policy drafting |
| Enterprise CMS Platform Operations (IIS, Umbraco, Sitecore hosting) | partial | - | deployment-environments-and-edge, sitecore-helix-unicorn, umbraco-delivery-conventions | AI runbook drafting |

Fill plan: IT-ops knowledge skills (low priority)

