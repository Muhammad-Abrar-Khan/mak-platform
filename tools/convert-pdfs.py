#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert the engineering PDFs to Markdown rubrics for the engineering-rubrics skill, only on this machine (local/overlay/).

Originals are opened read-only and never modified. Plain text extraction only (no OCR).
Writes <slug>.md files and a report. The routing table is skills/engineering-rubrics/references/INDEX.md.
Usage: python tools/convert-pdfs.py --src DIR
"""
import argparse, collections, hashlib, json, re, shutil, sys
from pathlib import Path
import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "local" / "overlay" / "skills" / "engineering-rubrics" / "references"  # never committed: such PDFs are usually copyrighted

DOMAIN = {  # filename stem -> (domain, when to use)
    "software-architect": ("Architecture", "system/software architecture decisions"), "software-design-architecture": ("Architecture", "clean architecture, SOLID, design principles"),
    "system-design": ("Architecture", "distributed systems and scaling"), "backend": ("Backend", "core backend architecture checklist"),
    "API Security Best Practices": ("Security", "API authn/authz, rate limits, headers"), "cyber-security": ("Security", "general security topics"), "devsecops": ("Security", "pipeline security, shift-left"),
    "Backend Performance Best Practices": ("Backend", "backend performance review"), "Frontend Performance Best Practices": ("Frontend", "web vitals and frontend performance"),
    "aspnet-core": ("Backend", "ASP.NET Core topics"), "nodejs": ("Backend", "Node.js topics"), "python": ("Languages", "Python topics"), "django": ("Languages", "Django topics"),
    "postgresql-dba": ("Data", "PostgreSQL administration and tuning"), "sql": ("Data", "SQL and data modeling"), "redis": ("Data", "Redis caching and structures"),
    "mongodb": ("Data", "MongoDB"), "elasticsearch": ("Data", "Elasticsearch"), "graphql": ("Backend", "GraphQL APIs"),
    "frontend": ("Frontend", "frontend architecture"), "react": ("Frontend", "React"), "nextjs": ("Frontend", "Next.js"), "angular": ("Frontend", "Angular"),
    "javascript": ("Frontend", "JavaScript"), "typescript": ("Frontend", "TypeScript"), "html": ("Frontend", "HTML and semantics"), "css": ("Frontend", "CSS"),
    "design-system": ("Frontend", "design systems and tokens"), "ux-design": ("Frontend", "UX design"), "product-design": ("Frontend", "product design"),
    "full-stack": ("Backend", "full-stack integration"), "qa": ("Quality", "QA and test automation"), "code-review": ("Quality", "code review practice"),
    "git-github": ("Quality", "Git and GitHub workflow"), "vibe-coding": ("Quality", "AI-assisted coding practice"),
    "devops": ("DevOps", "DevOps practices"), "docker": ("DevOps", "Docker"), "kubernetes": ("DevOps", "Kubernetes"), "terraform": ("Cloud", "Terraform/IaC"),
    "aws": ("Cloud", "AWS"), "AWS Best Practices": ("Cloud", "AWS best practices"), "cloudflare": ("Cloud", "Cloudflare/edge"), "linux": ("DevOps", "Linux"),
    "network-engineer": ("DevOps", "networking"), "shell-bash": ("DevOps", "shell scripting"),
    "ai-agents": ("AI", "agent design"), "ai-engineer": ("AI", "LLM/RAG applications"), "inference-engineering": ("AI", "inference engineering"),
    "forward-deployed-engineer": ("Career", "forward-deployed engineering"), "seo": ("Career", "technical SEO"),
}


def slug(stem): return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")


def convert(pdf):
    doc = fitz.open(pdf)                      # read-only open
    lines, sizes = [], collections.Counter()
    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                spans = [s for s in l["spans"] if s["text"].strip()]
                if not spans: continue
                text = "".join(s["text"] for s in spans).strip()
                size = max(s["size"] for s in spans); bold = any(s["flags"] & 16 for s in spans)
                lines.append((page.number + 1, text, round(size, 1), bold)); sizes[round(size, 1)] += len(text)
    body = sizes.most_common(1)[0][0] if sizes else 10
    md, prev_h = [], None
    for pg, text, size, bold in lines:
        if text.lower().startswith("find the detailed version") or text.lower() in ("roadmap.sh", "along with other similar roadmaps"): continue
        if size >= body + 3: md.append(f"\n# {text}\n")
        elif size >= body + 1 or (bold and len(text) < 60): md.append(f"\n## {text}\n")
        elif re.match(r"^[\u2022\u25cf\u25aa\u2023\-\*]\s*", text): md.append("- " + re.sub(r"^[\u2022\u25cf\u25aa\u2023\-\*]\s*", "", text))
        else: md.append("- " + text)
    n = doc.page_count; doc.close()
    return "\n".join(md).strip() + "\n", n, len(lines)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True, help="folder with the PDFs"); a = ap.parse_args()
    src = Path(a.src); OUT.mkdir(parents=True, exist_ok=True)
    report, rows, problems = [], [], []
    for pdf in sorted(src.glob("*.pdf"), key=lambda p: p.name.lower()):
        before = hashlib.sha256(pdf.read_bytes()).hexdigest()
        try:
            text, pages, nlines = convert(pdf)
        except Exception as e:
            problems.append((pdf.name, f"{type(e).__name__}: {e}")); continue
        ok = nlines >= 5 and len(text) > 200
        if not ok: problems.append((pdf.name, f"little or no extractable text ({nlines} lines): needs OCR or manual review"))
        out = OUT / f"{slug(pdf.stem)}.md"
        out.write_text(f"<!-- source: {pdf.name} ; converted by tools/convert-pdfs.py ; text extraction only -->\n\n" + text, encoding="utf-8")
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == before
        dom, use = DOMAIN.get(pdf.stem, ("Other", ""))
        rows.append((dom, pdf.stem, out.name, use, pages, ok))
        report.append({"source": pdf.name, "markdown": out.name, "pages": pages, "lines": nlines, "chars": len(text), "ok": ok, "sha256_source": before})
    mc = src / "Master-Curriculum.md"
    if mc.exists():
        shutil.copy2(mc, OUT / "master-curriculum.md"); rows.append(("Index", "Master-Curriculum", "master-curriculum.md", "overall learning curriculum and topic map", 1, True))
    json.dump({"source_dir": str(src), "converted": len(report), "problems": problems, "files": report}, open(ROOT / "reports" / "pdf-conversion-report.json", "w"), indent=2)
    print(f"converted {len(report)} PDFs (+master curriculum); problems: {len(problems)}")
    for n, w in problems: print("  -", n, w)


if __name__ == "__main__":
    main()
