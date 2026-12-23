# Playbook: kab kya use karein (Roman Urdu)

Ek hi system, do jagah: **Claude Code** aur **Antigravity**. Dono mein ek jaisi skills, agents aur safety hai. Aap sirf apna kaam likhein; AI pehle `work-router` skill se tay karta hai ke kaun si skill/agent lagani hai.

## 0. Pehli dafa (naya computer)
1. Repo clone karein aur folder apne AI tool mein kholein.
2. Likhein: "set up mak". AI chand sawal poochega: naam, zabaan, technologies, kaam, commit/push se pehle kahan poochna hai, folders, aur wo alfaz jo kabhi publish na hon.
3. Jawab sirf `local/profile.json` mein rehte hain (git ignore karta hai). Khud chalana ho: `python tools/mak-setup.py`.

4. Terminal se poora tareeqa (Python 3.12 ya naya chahiye; Mac/Linux par `python3`):
```
git clone https://github.com/Muhammad-Abrar-Khan/mak-platform.git
cd mak-platform
python tools/mak-setup.py          # sawal
python tools/sync.py --dry-run     # kya badlega, abhi kuch nahi likhta
python tools/sync.py --apply       # Claude Code aur Antigravity mein lagao
python tools/mak-everywhere.py --apply   # sirf Codex, Copilot, Cline, Continue, OpenCode, Rovo Dev ke liye
python tools/sync.py --verify      # aakhir mein OK aana chahiye
```
5. Kisi bhi project mein **naya session** kholein aur kaam likhein. Jawab badalna ho: `python tools/mak-setup.py --set languages="Roman Urdu"`, phir `sync.py --apply`.
6. Naya version: `git pull`, phir `sync.py --dry-run` aur `--apply`. Hatana ho ya masla aaye: README ke "Remove" aur "Problems" hisse dekhein.

## 1. Roz ka tareeqa (3 qadam)
1. Naye ya purane project ka folder kholein (Claude ya Antigravity).
2. Kaam seedha likhein, jaise: "Is Umbraco site mein news page ka naya block banao" ya "is WordPress plugin ka performance check karo".
3. AI loop chalata hai: **samjho -> plan -> karo -> verify -> alag reviewer se review -> report**. Aap sirf report aur diff dekhein, phir khud commit/push karein.

Agar AI ko kuch maloom na ho to woh poochhega: environments aur URLs, kaun deploy karta hai, aage Azure Front Door/CDN hai ya nahi, versions, zabaan (EN/AR). Ye sawal aap ke masail (UAT par chalta nahi, URL alag) rokne ke liye hain.

## 2. Kaam ke hisaab se
| Kaam | AI kya lagata hai |
|---|---|
| Client ki Umbraco site (13 ya 17) | umbraco-delivery-conventions, cms-content-modeling, agent umbraco-specialist. 17 ke backoffice extensions ke liye umbraco-* skills. **13 ka backoffice in skills mein cover nahi** |
| Sitecore | sitecore-helix-unicorn, agent sitecore-specialist (net48; ASP.NET Core wali cheezein nahi) |
| WordPress | wordpress-router, wp-plugin-development, wp-block-development, wp-block-themes, wp-rest-api, wp-wpcli-and-ops, wp-performance, wp-phpstan. WooCommerce ki skill abhi nahi. wp-cli sirf local/staging par |
| Shopify | abhi install nahi (unki telemetry pehle band karni hogi) |
| Nayi site shuru se aakhir tak | feature-delivery + figma-to-component + seo + accessibility + deployment-environments-and-edge + release-readiness |
| .NET / SQL | dotnet-enterprise-engineering, database-engineering, agents dotnet-backend-architect, database-reviewer |
| Next.js / portfolio | nextjs-typescript-engineering, frontend-design, theme-factory, seo |
| Bug / test fail | bugfix-and-debugging, debugging-and-root-cause, tdd-workflow |
| **Security: "hacker aa sakta hai?"** | security-assessment (review), security-gate (scanner), api-security-audit, agent security-reviewer |
| **Local par chalta, UAT/prod par nahi; Front Door; naya domain** | deployment-environments-and-edge (forwarded headers, allowed hosts, CORS/CSP, cookies, OIDC redirect, reCAPTCHA, robots/canonical per host) |
| **QA: link ya localhost par smoke test, 2 URLs ka compare** | qa-smoke-and-compare, web-qa, agent web-qa-tester. Example: "https://uat.site.com aur https://www.site.com compare karo, smoke run karo". Yeh sirf parhta hai (GET), form submit ya login nahi karta; login/forms wale flows local/staging par webapp-testing se |
| SEO, digital marketing | seo, content-engine, article-writing, brand-voice, market-research |
| Social posts | content-engine se **draft**; post aap khud karte hain ya har baar saaf ijazat dete hain (auto-posting tool jaan-boojh kar install nahi) |
| Video / reels | hyperframes, hyperframes-registry, slideshow (jo host mein installed hon) |
| Reports, proposals, decks, kitab ke baab | doc-coauthoring, theme-factory |
| Research, Seerat, kitab ya lecture | research-ops, scientific-thinking-literature-review. **Har hawala/quote source ke saath; kuch invent nahi hoga** |
| Export / trade | customs-trade-compliance (HS code, Incoterms; US-misaal, apni destination ke liye verify karein), logistics-exception-management, inventory-demand-planning |
| Duplicate / migrated content | cms-content-modeling (source-to-target map), canonical/hreflang ka khayal, SEO duplicate-risk pehle batana |
| Automation workflows | pehle design (trigger, input, output, failure, approval); Claude `/schedule`, `/loop`; bahar post/send/kharch har baar ijazat se |

## 3. Safety wada (hamesha)
- Setup mein aap ne jo folder diya (ya har jagah), wahan AI commit, push aur PR se pehle poochta hai. Baqi jagah kaam mukammal hone par commit khud karta hai; push, PR aur deploy sirf aap ke kehne par.
- Bahar ki duniya mein kuch (post, email, live publish, upload) sirf aap ke kehne par; draft aur local files hamesha theek.
- Secrets kabhi print nahi hote (sirf file aur key ka naam). Client ka data aap ki machine par rehta hai.
- Hadood: yeh OS-level sandbox nahi. Approval mein galti se "yes" dabana chal jata hai. Details: docs/security-model.md.

## 4. Kuch jaan-boojh kar install NAHI
claude-mem (har cheez capture + telemetry), gstack, superpowers (commit/push karwate hain), Claude-BugHunter (offensive), social-publisher/crosspost/x-api (khud post karte hain), videodb, lead-intelligence, data-scraper-agent. Wajah: registry/adoption-register.json.

## 5. Privacy: telemetry band karein (aap khud chalayein)
`media-use` (HyperFrames) default par PostHog ko anonymous usage bhejti hai. Band karne ke liye PowerShell mein:
```
setx DO_NOT_TRACK 1
```
Phir apps dobara kholein. (Semgrep pehle se metrics-off shim se chalta hai.)

## 6. Dekh-bhal ke commands (platform folder se)
```
python tools/sync.py --dry-run     # kya badlega
python tools/sync.py --apply       # lagao
python tools/verify-installation.py --measure
python tools/storage-audit.py      # C: drive par kya kitna (sirf report)
python tools/onboard-project.py <project-path>   # naya/purana project (dry-run)
```
Naya skill/agent add karna ho: platform mein banao, `sync.py --apply`. Bahar ka koi repo: pehle review (docs/security-model.md), phir `tools/vendor-external.py`.

## 7. Context ka kharcha
Ab har host mein ~71 platform skills ke naam/description hamesha load hote hain (andaza ~8k tokens). Agar kam karna ho to jo skills aap nahi chalate (maslan `wp-*`, `umbraco-*` backoffice) unhein `tools/vendor-external.py` ki list se hata kar dobara sync karein; ya project-level par rakhein.
