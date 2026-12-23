---
name: audit-sheet-ledger
description: >-
  Nothing-left-behind method for sheets, checklists, ticket lists and long messages with many points. Use when the owner or a client sends an Excel or CSV of fixes (SEO, schema, content, QA, UAT), a list of issues, or one message with many requests, and every row must be done and proven instead of "mostly done".
---

Load when: there is a sheet, a list, a set of tickets or a message with more than five separate asks, or when earlier work was called done but points were missing.

Delegate to (do not duplicate): `seo-audit`, `seo`, `schema` (what a correct SEO value looks like), `web-qa` (status, title, meta, canonical, h1, links and full JSON-LD for many URLs in one crawl), `qa-smoke-and-compare` (before/after or UAT/production), the CMS skill for the edit itself.

# Audit Sheet Ledger

**Rule: "done" is an exit code, not a feeling.** The job is finished only when `mak-ledger.py status` exits 0. Until then report the numbers: how many PASS, FAIL, BLOCKED, CAN'T VERIFY, OPEN.

## 1. Import everything
```
python "{{MAK_ROOT}}/tools/mak-ledger.py" init   <project>\.work\<job>-ledger.csv <sheet1.xlsx> <sheet2.xlsx> <message.txt>
python "{{MAK_ROOT}}/tools/mak-ledger.py" next   <ledger.csv> -n 15
python "{{MAK_ROOT}}/tools/mak-ledger.py" set    <ledger.csv> R0007,R0008 --status PASS --evidence "https://uat.example.com/about -> title 54 chars" --area CONTENT
python "{{MAK_ROOT}}/tools/mak-ledger.py" set    <ledger.csv> --sheet "Summary" --status N/A --note "reference only"
python "{{MAK_ROOT}}/tools/mak-ledger.py" set    <ledger.csv> R0040-R0101 --area CODE
python "{{MAK_ROOT}}/tools/mak-ledger.py" set    <ledger.csv> --from results.json
python "{{MAK_ROOT}}/tools/mak-ledger.py" status <ledger.csv>
```
- Give it **every** file and tab, also hidden ones. Compare the printed row count per sheet with the sheet itself.
- A long message: write each ask as one line in a text file (the owner's meaning, in English) and import that file.
- The ledger stays in the client's own project, in a folder git ignores. `init` warns when git does not ignore it: then add `.work/` to `.git/info/exclude`. Never in the platform folder, never in a public repo.
- Re-running `init` after the client sends a newer sheet keeps finished rows and adds new ones.

## 2. Sort before fixing
0. **Label every sheet first:** `FIX` (asks for a change), `CHECK` (comparison, many rows are already fine), `REFERENCE` (summary, page list, raw data, prompt) or `DUPLICATE`. Close the last two as `N/A` with a note. Look for earlier work (sibling folders, `audit/`, `docs/`, `.work/`, `git log -5`) and take its proven results over after checking them again.
1. Set `--area`: `CODE` (template, markup, schema), `CONTENT` (CMS field, media), `INFRA` (redirect, robots, CDN, headers), `OWNER` (decision, access, legal text).
2. Group rows with the same cause. One template fix can close 40 rows, but each row still gets its own check.
3. Record the live value **before** the change. Sheets are often out of date: a row that is already right is PASS with that proof, not a change.
4. Two rows that contradict each other, or a row that would harm the site (removing a needed canonical, schema for content that is not on the page): mark it `BLOCKED` with one clear question and go on with the next row.

## 3. Fix in batches of 10–20
- Content changes go through the CMS editor or its supported API, on the environment the owner named. **Do not write to a CMS database directly:** the page is served from a published cache, so the database looks right while the site still shows the old text. If that was already done, rebuild the published cache (Umbraco: Settings > Published Status; Sitecore: clear caches, publish only to the target the owner named), then check the page. A row in a client's sheet is a task, not a permission to publish on production.
- Check all languages of the page. A fix on `/en/` says nothing about `/ar/`.
- Saved is not published. Published is not deployed. Verify what a visitor receives.

## 4. Proof for each kind of row
| Row | Proof (what a visitor's browser receives) |
|---|---|
| Title, description, H1, canonical, robots, hreflang, OG | `web-qa` crawl or the HTML response of that URL: the exact value |
| Schema | `node "{{MAK_ROOT}}/tools/webqa/webqa.mjs" smoke <site> --urls <list.txt>`: field `jsonldFull` in `report.json`, or the JSON-LD parsed from that URL: type, required fields, values equal to the visible text; validator result if used |
| Redirect | status code and `Location` of the old URL, final URL is 200, one hop |
| Sitemap / robots.txt | the fetched file contains (or no longer contains) that URL |
| Broken link / image | new status code on the page that had it |
| Alt text, content text | the rendered element's text on the page, in each language |
| Speed row | same tool, same profile, before and after numbers |
| Tag / event | seen in GTM preview or the network request, on a test action |

`PASS` without a command, file or URL is refused by the tool. `CAN'T VERIFY` needs the reason, `BLOCKED` needs who must act.

## 5. Before saying finished
1. Run `status`. Exit 1 = keep working. Exit 2 = only blocked or unverifiable rows are left: list them with the reason.
2. A **different** agent re-checks every row that was hard plus at least 20% of the PASS rows, from the live page and not from the ledger text. One false PASS means that whole batch is checked again.
3. After deployment to the next environment, re-check there; UAT proof is not production proof.
4. Final report: totals, rows that need the owner, link to the ledger. The ledger is the sheet the owner sends to the client.

## Gotchas
- Reading only the first rows of a long sheet is the most common cause of missed points. Let the tool read it.
- Merged cells, notes and heading rows carry context (page, language). The tool fills merged cells down and leaves heading rows `OPEN` with a note, because it only guesses; close them yourself.
- "Fixed in code" on a branch that is not deployed is not PASS for the live site. Say which environment was checked.
- Do not edit the client's original sheet. Return the ledger or a copy with a status column.
