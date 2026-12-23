# -*- coding: utf-8 -*-
"""Capability taxonomy, part A: domains 01-06. Curated from the owner's brief plus general industry knowledge (UNVERIFIED against
external standards). Coverage fields name platform components; build-capability-map.py verifies every name exists.
S(name, concepts, tools, ai_automation, quality_standard, practical_task, evaluation, dedicated=[], related=[], rubrics=[])"""


def S(name, concepts, tools, ai, quality, task, evaluation, ded=(), rel=(), rub=(), rules=()):
    return dict(name=name, concepts=concepts, tools=tools, ai_automation=ai, quality_standard=quality, practical_task=task,
                evaluation=evaluation, dedicated=list(ded), related=list(rel), rubrics=list(rub), rules=list(rules))


DOMAINS_A = [
 dict(id="01", name="Business & Strategy", tier="P1", specs=[
  S("Business Analysis", "requirements elicitation; stakeholder analysis; process mapping; user stories; acceptance criteria", "Miro, Jira, Confluence", "AI drafts BRD/user stories from meeting notes; traceability checks", "traceable, testable requirements", "write BRD and user stories for a feature", "requirement coverage; change-request rate", rel=["feature-delivery", "doc-coauthoring", "planner"]),
  S("Product Management & Strategy", "discovery; prioritisation; roadmap; PRD; go/no-go", "Productboard, Notion", "AI-assisted discovery synthesis and PRD drafting", "evidence-based decisions", "PRD plus prioritised roadmap", "adoption; retention; delivered value", rel=["market-research", "architecture-decision-records"]),
  S("Market & Competitive Research", "market sizing; competitor tiers; positioning; source attribution", "web search, Similarweb, Ahrefs", "agent-led research with cited sources", "every claim sourced and dated", "competitor comparison report", "decision usefulness; citation accuracy", ded=["market-research", "research-ops"], rel=["deep-research"]),
  S("Import/Export, Customs & Logistics", "HS classification; Incoterms; FTAs; freight exceptions; claims", "customs portals, freight forwarders", "AI-assisted document prep and exception triage (human verifies)", "advisory only; verify per jurisdiction", "export document checklist and landed-cost review", "clearance time; claim recovery; duty accuracy", ded=["customs-trade-compliance", "logistics-exception-management"]),
  S("Inventory & Demand Planning", "forecasting; ABC/XYZ; safety stock; reorder points", "spreadsheets, ERP", "AI forecasting with human override", "forecast error tracking", "reorder-point plan for key SKUs", "stockouts; forecast MAPE", ded=["inventory-demand-planning"]),
  S("Proposals & Business Documents", "structure; storytelling; reader testing; theming", "Docs, Word, slides", "co-authoring workflow with reader test", "clear structure; accurate figures", "client proposal and deck", "acceptance rate; revision count", ded=["doc-coauthoring", "theme-factory"]),
 ]),
 dict(id="02", name="Marketing & Growth", tier="P0", specs=[
  S("Traditional SEO", "keywords; on-page; off-page; SERP features; search intent", "Search Console, Ahrefs, Screaming Frog", "AI-assisted audits and keyword clustering", "search engine guidelines", "on-page SEO audit with fix list", "rankings; organic clicks", ded=["seo", "seo-audit"], rub=["seo"]),
  S("Technical SEO", "crawling; indexing; sitemaps; canonicalisation; robots; Core Web Vitals", "Screaming Frog, Search Console, Lighthouse", "automated crawl and diff (web-qa)", "indexable, fast, consistent signals", "technical SEO audit", "indexation; CWV; crawl errors", ded=["seo", "seo-audit", "web-qa"], rel=["deployment-environments-and-edge"]),
  S("Local SEO", "Google Business Profile; citations; NAP consistency; reviews", "GBP, BrightLocal", "AI review replies and citation audits", "NAP consistency", "local listing audit", "map pack rank; calls", rel=["seo"]),
  S("E-commerce SEO", "product schema; category pages; product feeds; faceted navigation", "Merchant Center, schema validators", "programmatic product copy", "valid structured data", "product/category optimisation", "product impressions; revenue", rel=["seo", "schema"]),
  S("International SEO", "hreflang; multilingual; geo-targeting; RTL", "Search Console, hreflang checkers", "automated hreflang validation (web-qa compare)", "correct hreflang/canonical per host", "hreflang and locale audit", "wrong-locale impressions", rel=["web-qa", "deployment-environments-and-edge", "seo"]),
  S("Semantic SEO", "entities; topical authority; knowledge graph; intent mapping", "Kalicube, NLP APIs", "AI topic maps and entity extraction", "topical completeness", "topic cluster plan", "topic share of voice", rel=["seo", "content-engine"]),
  S("Programmatic SEO", "template pages; data-driven landing pages; structured data; quality control", "CMS templates, scripts", "AI-generated page data with QA", "no thin or duplicate pages", "template-driven landing set", "indexed pages; traffic per template", ded=["programmatic-seo"], rel=["schema"]),
  S("Structured Data / Schema", "JSON-LD; schema.org types; rich results", "Rich Results Test", "AI schema generation with validation", "valid, accurate markup", "schema for key page types", "rich result eligibility", ded=["schema"]),
  S("AEO / GEO / LLMO (AI search)", "answer engines; generative engine optimisation; citations in AI answers; entity clarity", "AI search trackers", "AI visibility audits (definitions not standardised)", "accurate entity and facts; not a replacement for SEO", "AI-search visibility review", "citation/mention rate", rel=["seo", "content-engine"]),
  S("Social SEO", "platform search discoverability; captions; hashtags", "TikTok/YouTube/Pinterest search", "AI caption and keyword suggestions", "platform policies", "social search optimisation plan", "search-driven views", rel=["content-engine"]),
  S("App Store Optimization", "ASO keywords; screenshots; ratings", "AppTweak", "AI listing tests", "store guidelines", "store listing audit", "installs; conversion", []),
  S("PPC / Paid Search", "keyword bidding; ad copy; quality score; negative keywords", "Google Ads", "AI ad copy and bid suggestions (human approves spend)", "ad policies; budget caps", "search campaign structure", "CPA; ROAS", []),
  S("Paid Social", "audiences; creative testing; pixels; attribution", "Meta, LinkedIn, TikTok Ads", "AI creative variants", "ad policies", "paid social test plan", "CPL; ROAS", []),
  S("Conversion Rate Optimization", "funnels; A/B testing; page CRO; forms; trust signals", "Hotjar, GA4, VWO", "AI hypothesis generation", "statistically valid tests", "landing page CRO review", "conversion rate; test velocity", ded=["cro"]),
  S("Growth Marketing", "acquisition; activation; retention; referral; experiments", "GA4, Mixpanel", "AI experiment ideation", "measured experiments", "growth experiment backlog", "funnel metrics", rel=["market-research", "content-engine"]),
  S("Email Marketing", "segmentation; automation flows; deliverability; copy", "Mailchimp, Klaviyo", "AI sequences (sending needs owner approval)", "consent; deliverability", "welcome/nurture sequence", "open/click/conversion", ded=["emails"]),
  S("Marketing Analytics & Tracking", "GA4; GTM; attribution; funnels; dashboards; consent", "GA4, GTM, Looker Studio", "AI tracking-plan checks", "consent-aware, accurate tracking", "GTM/GA4 tracking plan", "data accuracy; attribution", ded=["conversion-tracking"]),
  S("Affiliate & Influencer Marketing", "partnerships; referral tracking; creator briefs", "affiliate networks", "AI outreach drafts (owner sends)", "disclosure rules", "creator brief", "ROI per partner", []),
  S("Social Media Content & Calendar", "platform-native formats; repurposing; scheduling", "Buffer, native schedulers", "AI drafts per platform; owner posts", "platform policies", "30-day content calendar", "reach; engagement", ded=["content-engine"]),
 ]),
 dict(id="03", name="Content & Communication", tier="P0", specs=[
  S("Content Strategy & Research", "audience; pillars; calendar; gap analysis", "Notion, Ahrefs", "AI research and calendar drafts", "audience-fit", "content strategy doc", "traffic; engagement", rel=["content-engine", "market-research"]),
  S("Copywriting (conversion)", "headlines; value proposition; CTAs; objection handling", "docs, A/B tools", "AI drafts with human edit", "clear, truthful claims", "landing page copy", "conversion rate", ded=["copywriting", "copy-editing"]),
  S("SEO Content Writing", "intent; structure; entities; internal links", "SEO tools", "AI outlines and drafts", "helpful, original content", "pillar article", "organic traffic", ded=["article-writing", "seo"]),
  S("Technical Writing & Documentation", "accuracy; structure; examples; versioning", "Markdown, docs-as-code", "AI drafts verified by engineer", "accurate, testable steps", "README / API docs", "support tickets avoided", ded=["doc-coauthoring", "architecture-decision-records"]),
  S("UX Writing & Microcopy", "labels; errors; empty states; tone", "Figma", "AI microcopy variants", "plain language; accessibility", "error-message set", "task success", rel=["copywriting"]),
  S("Scriptwriting & Storytelling", "hooks; arcs; pacing; CTA", "docs", "AI script drafts", "brand voice fit", "60-second video script", "retention", rel=["content-engine", "article-writing"]),
  S("Brand Voice", "tone; vocabulary; do/don't; consistency", "style guides", "voice profile from real samples", "consistent voice", "voice guide", "voice consistency score", ded=["brand-voice"]),
  S("Research Writing & Literature Review", "search planning; screening; synthesis; citation checks", "Zotero, Google Scholar", "AI-assisted screening with human verification", "every citation verifiable", "literature review chapter", "source accuracy", ded=["scientific-thinking-literature-review", "research-ops"], rules=["external-actions"]),
  S("Editorial QA & Fact-Checking", "fact verification; sourcing; plagiarism/duplicate checks", "search, fact-check tools", "AI flags claims to verify", "no invented quotes or sources", "fact-check pass", "errors caught pre-publish", rel=["research-ops", "copy-editing"], rules=["external-actions"]),
  S("Case Studies, Whitepapers, Newsletters", "problem-solution-result; evidence; narrative", "docs", "AI drafts from client facts", "client-approved facts", "case study", "leads generated", rel=["article-writing", "emails"]),
  S("Content Repurposing", "one source to many formats", "docs", "AI repurposing pipeline", "format-appropriate", "blog to social/video/email set", "assets per source", ded=["content-engine"]),
 ]),
 dict(id="04", name="Graphic & Visual Design", tier="P0", specs=[
  S("Graphic Design Fundamentals", "hierarchy; balance; contrast; composition; gestalt", "Figma, Illustrator, Photoshop", "AI moodboards and layout variants", "clear hierarchy; legible", "poster/social creative", "clarity tests", rel=["frontend-design", "theme-factory"]),
  S("Logo Design", "symbolism; geometry; negative space; scalability", "Illustrator, Affinity", "AI concept exploration", "works in 1 colour and small sizes", "logo concept set", "recall; versatility", []),
  S("Brand Identity & Guidelines", "visual language; usage rules; tokens", "Figma", "AI guideline drafting", "documented, consistent", "brand guidelines doc", "consistency across touchpoints", rel=["theme-factory", "brand-voice"]),
  S("Typography", "kerning; tracking; leading; pairing; Arabic/Urdu type", "Google Fonts, Glyphs", "AI pairing suggestions", "readable; RTL support", "type system for brand", "readability", []),
  S("Color Theory", "hue; saturation; value; contrast; palettes; accessibility", "Figma, Coolors", "AI palette generation with contrast check", "WCAG contrast", "brand palette", "contrast pass rate", rel=["theme-factory", "accessibility"]),
  S("Layout & Grid Systems", "grids; whitespace; alignment; responsive", "Figma", "AI layout suggestions", "consistent grid", "page layout system", "visual consistency", rel=["frontend-design"]),
  S("Illustration & Icons", "vector vs raster; style consistency", "Illustrator, Procreate", "AI illustration assets (licence check)", "consistent style; licensed", "icon set", "style consistency", []),
  S("Packaging & Print Design", "dielines; CMYK; bleed; resolution; materials; prepress", "Illustrator, InDesign", "AI mockups; human prepress check", "print-ready files", "packaging dieline and label", "print proof accuracy", []),
  S("Infographics & Data Visualisation", "information hierarchy; chart choice", "Figma, Datawrapper", "AI chart drafts", "accurate encoding", "one-page infographic", "comprehension", []),
  S("Photo Editing & Product Photography", "lighting; retouching; colour accuracy; backgrounds", "Photoshop, Lightroom", "AI background removal and enhancement", "colour-accurate product images", "product image set", "return rate; conversion", []),
  S("3D Design & Rendering", "modeling; texturing; lighting; rendering", "Blender", "AI-assisted textures", "render quality", "product 3D render", "realism", []),
  S("Design Systems", "tokens; components; documentation; governance", "Figma, Storybook", "design-to-code sync", "reusable, accessible components", "token + component library", "reuse rate", ded=["figma-to-component"], rub=["design-system"]),
 ]),
 dict(id="05", name="Video, Audio & Motion", tier="P0", specs=[
  S("Cinematography (camera, framing)", "angles; movements; composition; rule of thirds; depth of field; focal length", "camera, gimbal", "AI shot lists and storyboards", "intentional framing", "shot list for a product video", "viewer retention", []),
  S("Lighting", "three-point; key/fill/back; hard vs soft; colour temperature; practicals", "LED panels, softboxes", "AI lighting plans from references", "consistent exposure and colour", "lighting setup for product shots", "exposure consistency", []),
  S("Video Editing Craft", "continuity; match cuts; J/L cuts; pacing; montage; B-roll; multicam", "Premiere Pro, DaVinci Resolve, CapCut", "AI rough cuts and transcript editing", "clear story and pacing", "60-second promo edit", "completion rate", rel=["hyperframes", "media-use"]),
  S("Colour Correction & Grading", "exposure; white balance; LUTs; scopes; looks", "DaVinci Resolve", "AI auto-grade with human review", "consistent, accurate colour", "graded product video", "consistency across shots", rel=["media-use"]),
  S("Motion Graphics & Animation", "keyframes; easing; graph editor; kinetic typography; 2D/3D", "After Effects, HyperFrames, Blender", "AI-assisted motion templates", "smooth, legible motion", "animated title/logo sting", "polish; render performance", ded=["hyperframes", "hyperframes-registry", "remotion-to-hyperframes"]),
  S("Programmatic / HTML Video", "HTML-to-video; timelines; captions; data-driven video", "HyperFrames, Remotion", "scripted video generation", "reproducible renders", "template-driven social videos", "render success; time per video", ded=["hyperframes", "hyperframes-cli"]),
  S("Presentations & Live Decks", "narrative; fragments; speaker notes", "HyperFrames slideshow", "AI deck generation", "clear narrative", "client presentation", "audience clarity", ded=["slideshow", "theme-factory"]),
  S("Sound Design & Audio", "mixing; noise reduction; music; SFX; voiceover", "Audition, Resolve Fairlight", "AI voiceover and cleanup (external services)", "clean levels; licensed audio", "mixed voiceover track", "loudness standards", rel=["media-use"]),
  S("Subtitles & Transcription", "timing; readability; multilingual; RTL", "Whisper, captions tools", "AI transcription and translation", "accurate, readable captions", "captioned video in EN/AR/UR", "word error rate", rel=["media-use", "hyperframes"]),
  S("VFX & Compositing", "chroma key; rotoscoping; tracking; stabilisation", "After Effects, Fusion", "AI rotoscoping/cutouts", "clean composites", "green-screen composite", "artefact-free", rel=["media-use"]),
  S("Storyboarding & Pre-production", "shot lists; storyboards; scripts", "Figma, Boords", "AI storyboards", "clear intent", "storyboard for campaign video", "production rework", rel=["content-engine", "figma"]),
 ]),
 dict(id="06", name="UI/UX & Product Design", tier="P1", specs=[
  S("User Research", "interviews; surveys; ethnography; synthesis", "Maze, Dovetail", "AI transcription and theme synthesis", "unbiased sampling", "interview study and insight report", "insights acted on", []),
  S("Personas, JTBD & Journey Mapping", "personas; jobs to be done; journey maps; pain points", "Miro, Figma", "AI persona drafts from research", "evidence-based", "journey map", "friction points found", []),
  S("Information Architecture & User Flows", "sitemaps; navigation; card sorting; flows", "Optimal Workshop, Figma", "AI IA suggestions", "findability", "sitemap and key flows", "task findability", []),
  S("Wireframing & Prototyping", "low/high fidelity; interactions; prototypes", "Figma", "AI wireframes from prompts", "clear intent", "clickable prototype", "usability pass rate", rel=["figma-to-component"]),
  S("Usability Testing & Heuristic Evaluation", "task success; Nielsen heuristics; think-aloud", "Maze, Lookback, web-qa", "AI-assisted analysis; automated checks", "reproducible findings", "usability test report", "task success; SUS", rel=["web-qa", "webapp-testing"]),
  S("Accessibility (WCAG)", "WCAG 2.2 AA; ARIA; keyboard; contrast; screen readers", "axe, NVDA", "automated checks plus manual review", "WCAG 2.2 AA", "accessibility audit and fixes", "violations resolved", ded=["accessibility", "a11y-architect", "web-qa"]),
  S("UI Visual Design", "hierarchy; spacing; typography; colour; components", "Figma", "AI UI generation with design-system constraints", "consistent with design system", "screen designs", "design review pass", rel=["frontend-design", "theme-factory"]),
  S("Design Tokens & Design-to-Code", "tokens; variables; component mapping; visual diff", "Figma MCP, Storybook", "design-to-code agents", "tokens match design", "Figma frame to tested component", "visual diff within threshold", ded=["figma-to-component"], rub=["design-system", "ux-design", "product-design"]),
  S("Interaction & Micro-interactions", "feedback; motion; states; easing", "Framer, Lottie", "AI motion specs", "purposeful, accessible motion", "interaction spec", "perceived performance", []),
  S("Conversational & AI Interface Design", "prompts; turn-taking; guardrails; multimodal", "Voiceflow", "AI conversation design", "safe, clear flows", "chat flow", "resolution rate", []),
 ]),
]
