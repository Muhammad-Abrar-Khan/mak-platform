---
name: website-workflow
description: >-
  End-to-end website delivery: order of work, forms and buttons that must really work, checklist before buying a domain, and launch day. Use when building or finishing a whole site, when a form, button or checkout does not submit, before a launch or domain purchase, or when the owner asks to test every function.
---

Load when: the job is a whole website or a launch, a form or button does nothing, or every function of a site must be tested.

Delegate to (do not duplicate): `webapp-testing` and `web-qa` (browser checks), `qa-smoke-and-compare` (two URLs), `feature-delivery` (building), `release-readiness` and `deployment-environments-and-edge` (go-live), `frontend-design` (look).

# Website Workflow

## 1. Order of work
1. Inspect the repo: framework, dependencies, routes, components, CMS and APIs, design tokens (`python "{{MAK_ROOT}}/tools/mak-registry.py" project <path>`).
2. Understand business, audience and the one action a visitor should take.
3. Plan the smallest change. Keep business logic, auth, APIs, CMS content and SEO working. Never change framework for an animation.
4. Build responsive and accessible; real content only (no invented reviews, numbers or client names).
5. Verify in a browser at 1440 and 390 px, then an independent review.
6. Report measured results, gaps and owner steps.

## 2. Forms and buttons must really work
"The page shows a success message" proves nothing. Make a list first, then prove each line.

1. **Find them all:** search the code for `<form`, `onSubmit`, `onClick`, `action=`, `fetch(`, server actions, `mailto:`, `wa.me`; then click through the site. Put the list in a ledger (`audit-sheet-ledger.md`).
2. **For each one prove the whole chain** with test data on local or staging:

| Step | Proof |
|---|---|
| Button sends a request | network entry: URL, method, status |
| Server accepts valid data and rejects bad data | response for one good and two bad inputs |
| Data arrives | the database row, CRM contact or email in a test inbox |
| Visitor sees the truth | success only after the server said yes; a clear error when it said no; no double submit |
| Abuse | server-side validation, rate limit, spam check |
| Tracking | the event fires once, after success |

3. **On production** do not send test messages to real people. Without sending, check that the built JavaScript holds the real API address (not `localhost`, right variable name) and that the health route answers. Then give the owner one exact test and say what should arrive.
4. **Saved is not notified:** prove the database row and the email separately, and look for code that shows success although the email failed. Answer in three lines: works in code / reachable live / message received.

**Usual causes of "nothing happens":** no handler on the button; endpoint missing in production; environment variable not set there (report its name only); email domain not verified (SPF/DKIM) so mail is dropped; captcha key not valid for this domain; CORS; an error caught and hidden; success shown before the answer arrives; static hosting with an API route.

## 3. Before buying a domain
Can be finished on a preview address (`noindex`, unless it is the only public address the site has today):
- Design, content and all forms finished; 404 and 500 pages; favicon and share image.
- Site address comes from one setting, not written in many files (canonical, sitemap, schema, share image use it).
- Titles, descriptions, one H1, alt texts, sitemap and robots generated; schema matches visible text.
- Speed on a slow phone; keyboard and contrast check; security headers; no secrets in the browser bundle.
- Privacy policy, contact details, terms if something is sold.
- Backup and a way back to the previous version.

Choosing it (owner buys): short, easy to say on the phone, no hyphen; compare the **renewal** price, not the first-year price; check the name is not another company's trademark and that the social handles are free; the account must be in the owner's name with 2FA, auto-renew and privacy on.

## 4. Launch day
| After the domain is connected | Who |
|---|---|
| HTTPS works; www and non-www end on one address; old addresses redirect with 301 | agent checks |
| Remove `noindex`; canonical, sitemap and share image show the new domain | agent |
| Search Console (domain property) and sitemap submitted; analytics receives one visit | owner logs in, agent prepares |
| Email from the domain: SPF, DKIM, DMARC; one test mail lands in the inbox | owner DNS, agent checks |
| Smoke test every page again on the new address; forms as in section 2, point 3 | agent, owner sends the one test |
| Google Business Profile, social bios and WhatsApp catalog point to the new address | owner |

Deploy as the git rule allows (`permissions.md`), then check the live page.

## 5. Speed
Measure, find the bottleneck, make the smallest change, measure again (`performance-playbook.md`). The long technique list is for diagnosis, never a to-do list.

## Gotchas
- A form that works on localhost often fails live because of a missing variable or an unverified email domain. Check there too.
- Preview addresses that get indexed compete with the real domain. Keep them `noindex`.
- A redesign must keep old URLs or redirect them, or rankings drop.
