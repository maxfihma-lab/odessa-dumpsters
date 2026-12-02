# SEO reports

Runs in GitHub Actions (Actions tab) and emails the address in `seo/site.json`. Nothing here is served on the website (`_config.yml` excludes `seo/` from GitHub Pages).

| Workflow | When | What it sends |
|---|---|---|
| SEO weekly report | Mondays ~7 AM ET | 90-day clicks/impressions chart, top searches, searches at positions 8-20 with the next step for each, top-5 rankings with few clicks, the next page to write (topic picker), pages slipping in Google (page refresher), index status of recent pages. Saves `weekly_latest.json` to the `seo-data` branch for the Claude drafting agent |
| SEO blog index check | Daily ~8 AM ET | Only when a page went live 7 days ago: is it indexed, what to do if not, and the new-page checklist |
| SEO connection check | Manual | Tests the secrets, sends nothing |

A page's go-live date is the `datePublished` in its JSON-LD if it has one, otherwise the day the file was first committed. Every page must be in `sitemap.xml` (a test fails the PR otherwise).

Secrets (repo Settings > Secrets and variables > Actions): `GSC_SERVICE_ACCOUNT_JSON` and `GMAIL_APP_PASSWORD`, the same values as fihmaadvisory/fihma-advisory. Optional: `GSC_SITE` to override the property in `site.json`.

Same code as `seo/` in fihmaadvisory/fihma-advisory, made site-agnostic; site settings live in `seo/site.json`.
