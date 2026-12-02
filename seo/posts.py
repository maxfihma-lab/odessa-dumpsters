"""Finds the content pages in the repo and the date each went live: the datePublished in its
JSON-LD if it has one, otherwise the date the file was first committed to git."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import config as C

_LD = re.compile(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)
_CANON = re.compile(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', re.I)
_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)


@dataclass
class Post:
    path: str
    url: str
    title: str
    published: date


def _blog_posting(html: str) -> dict | None:
    for block in _LD.findall(html):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("@type") in ("BlogPosting", "Article", "NewsArticle"):
                return item
    return None


def git_added_date(path: Path) -> date | None:
    try:
        out = subprocess.run(["git", "-C", str(C.REPO_ROOT), "log", "--diff-filter=A", "--format=%cs", "--",
                              str(path.relative_to(C.REPO_ROOT))], capture_output=True, text=True, timeout=30).stdout
        dates = [l for l in out.split() if l]
        return date.fromisoformat(dates[-1]) if dates else None
    except Exception:
        return None


def parse_post(path: Path, root: Path | None = None) -> Post | None:
    root = root or C.REPO_ROOT
    html = path.read_text(encoding="utf-8", errors="replace")
    if "noindex" in html.lower() or "google-site-verification" in html.lower() or not _TITLE.search(html):
        return None
    item = _blog_posting(html) or {}
    if item.get("datePublished"):
        published = date.fromisoformat(str(item["datePublished"])[:10])
    else:
        published = git_added_date(path)
    if not published:
        return None
    canon = _CANON.search(html)
    rel = path.relative_to(root).as_posix()
    url = canon.group(1) if canon else f"{C.SITE_URL}/{rel}"
    title = (item.get("headline") or _TITLE.search(html).group(1)).split(" | ")[0].strip()
    return Post(path=rel, url=url, title=title, published=published)


def all_posts(root: Path | None = None) -> list[Post]:
    root = root or C.REPO_ROOT
    files = sorted({f for g in C.CONTENT_GLOBS for f in root.glob(g)})
    files = [f for f in files if f.relative_to(root).as_posix() not in C.CONTENT_EXCLUDE
             and f.name not in C.CONTENT_EXCLUDE and not f.name.startswith("google")]
    posts = [p for f in files if (p := parse_post(f, root))]
    return sorted(posts, key=lambda p: p.published, reverse=True)


def due_for_index_check(posts: list[Post], today: date, after_days: int = C.INDEX_CHECK_AFTER_DAYS) -> list[Post]:
    return [p for p in posts if (today - p.published).days == after_days]


def sitemap_urls(sitemap: Path | None = None) -> set[str]:
    sitemap = sitemap or C.SITEMAP
    if not sitemap.exists():
        return set()
    return {u.strip().rstrip("/") for u in re.findall(r"<loc>(.*?)</loc>", sitemap.read_text())}


def _path_for(url: str) -> str:
    """Normalize /x, /x.html, /x/ and /x/index.html to one form."""
    path = url.replace(C.SITE_URL, "") or "/"
    path = re.sub(r"(/index)?\.html$", "", path)
    return path.rstrip("/") or "/"


def inbound_links(post_url: str, root: Path | None = None) -> list[str]:
    """Other pages in the repo that link to this URL (relative or absolute links)."""
    root = root or C.REPO_ROOT
    target = _path_for(post_url)
    pages = []
    for f in sorted({f for g in ("*.html", "*/*.html") for f in root.glob(g)}):
        if f.name in C.NOT_CONTENT_PAGES or f.name.startswith("google"):
            continue
        html = f.read_text(encoding="utf-8", errors="replace")
        hrefs = {_path_for(h.split("#")[0].split("?")[0])
                 for h in re.findall(r'href="([^"]+)"', html)
                 if h.startswith("/") or h.startswith(C.SITE_URL)}
        own = _path_for("/" + f.relative_to(root).as_posix())
        if target in hrefs and own != target:
            pages.append(f.relative_to(root).as_posix())
    return pages


def launch_checklist(post: Post, root: Path | None = None) -> list[tuple[str, bool, str]]:
    """The seo-audit skill's 'shipping a new page' checklist, for what can be checked from the repo."""
    root = root or C.REPO_ROOT
    html = (root / post.path).read_text(encoding="utf-8", errors="replace")
    title = (_TITLE.search(html).group(1) if _TITLE.search(html) else "").strip()
    desc = re.search(r'<meta name="description" content="([^"]*)"', html, re.I)
    canon = _CANON.search(html)
    links = inbound_links(post.url, root)
    h1s = len(re.findall(r"<h1[\s>]", html, re.I))
    return [
        ("Linked from 3+ other pages", len(links) >= 3, f"{len(links)}: {', '.join(links) or 'none'}"),
        ("In sitemap.xml", post.url.rstrip("/") in sitemap_urls(root / "sitemap.xml"), ""),
        ("Self-referencing canonical", bool(canon) and canon.group(1).rstrip("/") == post.url.rstrip("/"), ""),
        ("Exactly one H1", h1s == 1, f"{h1s} found"),
        ("Title 60 characters or less", 0 < len(title) <= 60, f"{len(title)} chars"),
        ("Meta description 120-160 characters", bool(desc) and 120 <= len(desc.group(1)) <= 160,
         f"{len(desc.group(1)) if desc else 0} chars"),
        ("No noindex", "noindex" not in html.lower(), ""),
    ]
