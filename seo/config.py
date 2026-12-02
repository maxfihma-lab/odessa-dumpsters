"""Settings for the SEO reports. SITE.json (next to this file) holds the per-site values;
everything else here is shared by every site that uses this package."""
from __future__ import annotations

import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
SITEMAP = REPO_ROOT / "sitemap.xml"
_SITE = json.loads((Path(__file__).resolve().parent / "site.json").read_text())

SITE_NAME = _SITE["name"]                      # used in email subjects
SITE_URL = _SITE["url"].rstrip("/")
# Search Console property: "sc-domain:example.com" for a Domain property, or the full URL with a
# trailing slash for a URL-prefix property. The GSC_SITE secret overrides it.
GSC_SITE = os.environ.get("GSC_SITE") or _SITE["gsc_property"]
RECIPIENTS = _SITE["recipients"]
BRAND_TERMS = [t.lower() for t in _SITE.get("brand_terms", [])]
# Which files are content pages (guides, posts), relative to the repo root.
CONTENT_GLOBS = _SITE.get("content_globs", ["*.html"])
CONTENT_EXCLUDE = set(_SITE.get("content_exclude", ["index.html", "404.html"]))
# Pages that aren't about one topic: a search that only lands on these gets a new page.
NON_TOPIC_PAGES = set(_SITE.get("non_topic_pages", ["/"]))
# Only content pages under this path are watched for ranking drops ("/" = every page but the homepage).
CONTENT_PREFIX = _SITE.get("content_prefix", "/")
NOT_CONTENT_PAGES = set(_SITE.get("not_content_pages", ["404.html", "thank-you.html"]))

TZ = ZoneInfo("America/New_York")

# Search Console data runs about 2-3 days behind, so reports end this many days before today.
DATA_LAG_DAYS = 3

# Weekly report
CHART_DAYS = 90
TOP_QUERIES = 10
POST_IDEA_POSITION = (8.0, 20.0)   # average position range worth writing a post for
POST_IDEA_WINDOW_DAYS = 28         # look at 4 weeks so low-volume searches still show up
POST_IDEA_LIMIT = 15
POST_IDEA_MIN_IMPRESSIONS = 10     # raise to ~100 once the site has real traffic (seo-audit "striking distance" floor)
# "Weak click-through": ranking near the top but few clicks, so the title/description needs work.
CTR_FIX_MAX_POSITION = 5.0
CTR_FIX_MIN_IMPRESSIONS = 30
CTR_FIX_MAX_CTR = 0.03
RECENT_POST_DAYS = 60              # weekly email also lists index status of posts this new

# Topic picker: searches where Google shows us but no page is really about them (the homepage,
# see non_topic_pages in site.json), so a dedicated page has the best shot. Brand searches are skipped.
TOPIC_PICK_WINDOW_DAYS = 28
TOPIC_PICK_MIN_IMPRESSIONS = 5

# Page refresher: flag a content page when its last 28 days are clearly worse than the 28 before.
REFRESH_WINDOW_DAYS = 28
REFRESH_MIN_PREV_IMPRESSIONS = 50   # ignore posts too small to judge
REFRESH_POSITION_DROP = 3.0         # average position got this much worse, or
REFRESH_IMPRESSION_DROP = 0.40      # impressions fell this share

# Index check: inspect each page this many days after it went live.
INDEX_CHECK_AFTER_DAYS = 7

HISTORY_FILE = "seo-data/history.csv"   # files in seo-data/ are saved to the seo-data branch
