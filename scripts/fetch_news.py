#!/usr/bin/env python3
"""Fetch public tech-news RSS/Atom feeds and write news.json.

Uses only the Python standard library. A feed that fails is skipped so one
outage does not wipe the rest of the digest. The output file is left untouched
when the headlines are unchanged, which keeps the scheduled commit quiet.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "news.json"
USER_AGENT = (
    "Mozilla/5.0 (compatible; TechNewsBot/1.0; "
    "+https://github.com/basemh1234-sudo/tech-news)"
)
MAX_BYTES = 5_000_000
PER_SOURCE_LIMIT = 10
REQUEST_TIMEOUT = 25
SUMMARY_LIMIT = 220

# Feeds checked on 2026-12-10. Arageek has no working /tech/feed URL (404);
# the site-wide feed works and tech stories are tagged or linked under /tech/.
# tech-wd.com and unlimit-tech.com answered with a Cloudflare block, so they
# are not included.
SOURCES = [
    {
        "id": "verge",
        "name": "The Verge",
        "name_ar": "ذا فيرج",
        "lang": "en",
        "feed": "https://www.theverge.com/rss/index.xml",
        "site": "https://www.theverge.com",
    },
    {
        "id": "techcrunch",
        "name": "TechCrunch",
        "name_ar": "تك كرانش",
        "lang": "en",
        "feed": "https://techcrunch.com/feed/",
        "site": "https://techcrunch.com",
    },
    {
        "id": "arstechnica",
        "name": "Ars Technica",
        "name_ar": "آرس تكنيكا",
        "lang": "en",
        "feed": "https://feeds.arstechnica.com/arstechnica/index",
        "site": "https://arstechnica.com",
    },
    {
        "id": "wired",
        "name": "WIRED",
        "name_ar": "وايرد",
        "lang": "en",
        "feed": "https://www.wired.com/feed/rss",
        "site": "https://www.wired.com",
    },
    {
        "id": "aitnews",
        "name": "AIT News",
        "name_ar": "البوابة التقنية",
        "lang": "ar",
        "feed": "https://www.aitnews.com/feed/",
        "site": "https://www.aitnews.com",
    },
    {
        "id": "arageek",
        "name": "Arageek",
        "name_ar": "أراجيك",
        "lang": "ar",
        "feed": "https://www.arageek.com/feed/",
        "site": "https://www.arageek.com/tech",
        "tech_only": True,
    },
    {
        "id": "arabhardware",
        "name": "Arab Hardware",
        "name_ar": "عرب هاردوير",
        "lang": "ar",
        "feed": "https://arabhardware.net/feed",
        "site": "https://arabhardware.net",
    },
]

DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
TAG_RE = re.compile(r"(?s)<[^>]+>")
SCRIPT_RE = re.compile(r"(?is)<(script|style).*?>.*?</\1>")
BARE_AMP_RE = re.compile(r"&(?!(?:[a-zA-Z][a-zA-Z0-9]+|#[0-9]+|#x[0-9a-fA-F]+);)")
WHITESPACE_RE = re.compile(r"\s+")
TRAILING_CUT_RE = re.compile(r"(?:\s*\[\s*(?:…|\.\.\.)\s*\]|\s*…)+\s*$")
BOILER_RES = [
    re.compile(r"\s*The post .+ appeared first on .+$", re.I),
    re.compile(r"\s*This (?:article|story) originally appeared on .+$", re.I),
    re.compile(r"\s*Continue reading(?:\s+.+)?$", re.I),
    re.compile(r"\s*Read more\.?$", re.I),
    re.compile(r"\s*اقرأ أيضاً?:.*$"),
    re.compile(r"\s*ظهر هذا المقال أولاً على .+$"),
    re.compile(r"\s*نُشر المقال\b.*$"),
]
TRACKING_KEYS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "ocid",
}


def local_name(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def child(element: ET.Element, name: str) -> ET.Element | None:
    for node in element:
        if local_name(node.tag) == name:
            return node
    return None


def children(element: ET.Element, name: str) -> list[ET.Element]:
    return [node for node in element if local_name(node.tag) == name]


def unescape(value: str) -> str:
    current = value
    for _ in range(2):
        decoded = html.unescape(current)
        if decoded == current:
            break
        current = decoded
    return current


def inner_markup(element: ET.Element | None) -> str:
    if element is None:
        return ""
    chunks: list[str] = []
    if element.text:
        chunks.append(element.text)
    for node in list(element):
        chunks.append(ET.tostring(node, encoding="unicode", method="xml"))
        if node.tail:
            chunks.append(node.tail)
    return "".join(chunks)


def clean_html(value: str) -> str:
    value = SCRIPT_RE.sub(" ", value)
    value = TAG_RE.sub(" ", value)
    value = unescape(value)
    value = value.replace("\xa0", " ").replace("\u200b", "")
    value = WHITESPACE_RE.sub(" ", value).strip()
    value = value.strip(" \t\r\n-|–—")
    truncated = TRAILING_CUT_RE.search(value) is not None
    value = TRAILING_CUT_RE.sub("", value).strip()
    for pattern in BOILER_RES:
        value = pattern.sub("", value).strip()
    if truncated and value and value[-1] not in ".!?؟…":
        value += "…"
    return value


def clip(value: str, limit: int = SUMMARY_LIMIT) -> str:
    value = value.strip()
    if len(value) <= limit:
        return value
    cut = value[:limit].rsplit(" ", 1)[0]
    if len(cut) < int(limit * 0.6):
        cut = value[:limit].rstrip()
    return cut.rstrip("،,;: ") + "…"


def normalize_ar(value: str) -> str:
    value = DIACRITICS.sub("", value)
    return (
        value.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .casefold()
    )


def parse_date(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    parsed: datetime | None = None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        parsed = None
    if parsed is None:
        iso_value = value.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(iso_value)
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return ""
    path = parts.path or "/"
    if path != "/":
        path = path.rstrip("/")
    query_pairs = [
        (key, item)
        for key, item in urllib.parse.parse_qsl(parts.query, keep_blank_values=False)
        if key.lower() not in TRACKING_KEYS
    ]
    return urllib.parse.urlunsplit(
        (parts.scheme.lower(), parts.netloc, path, urllib.parse.urlencode(query_pairs), "")
    )


def dedupe_key(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return urllib.parse.urlunsplit((parts.scheme, host, parts.path, parts.query, ""))


def element_summary(element: ET.Element) -> str:
    description = clean_html(inner_markup(child(element, "description")))
    if not description:
        description = clean_html(inner_markup(child(element, "summary")))
    encoded = clean_html(inner_markup(child(element, "encoded")))
    summary = description if len(description) >= 40 else (encoded or description)
    summary = clip(summary)
    return summary if len(summary) >= 20 else ""


def element_categories(element: ET.Element) -> list[str]:
    found: list[str] = []
    for node in children(element, "category"):
        term = (node.attrib.get("term") or node.text or "").strip()
        if term:
            found.append(term)
    return found


def element_date(element: ET.Element) -> str | None:
    for name in ("published", "pubDate", "updated", "date"):
        node = child(element, name)
        if node is not None and node.text:
            parsed = parse_date(node.text)
            if parsed:
                return parsed
    return None


def rss_link(element: ET.Element) -> str:
    link = (child(element, "link").text or "").strip() if child(element, "link") is not None else ""
    if link.startswith("http"):
        return link
    guid = child(element, "guid")
    if guid is not None and (guid.text or "").strip().startswith("http"):
        return guid.text.strip()
    return ""


def atom_link(element: ET.Element) -> str:
    fallback = ""
    for node in children(element, "link"):
        href = (node.attrib.get("href") or "").strip()
        if not href:
            continue
        rel = node.attrib.get("rel", "alternate")
        if rel == "alternate":
            return href
        if not fallback:
            fallback = href
    return fallback


def parse_entry(element: ET.Element, link: str) -> dict | None:
    title = clip(clean_html(inner_markup(child(element, "title"))), 300)
    url = clean_url(link)
    published = element_date(element)
    if not title or not url or not published:
        return None
    summary = element_summary(element)
    if normalize_ar(summary) == normalize_ar(title):
        summary = ""
    return {
        "title": title,
        "summary": summary,
        "url": url,
        "published_at": published,
        "categories": element_categories(element),
    }


def parse_feed(payload: bytes) -> list[dict]:
    root = load_xml(payload)
    kind = local_name(root.tag)
    entries: list[dict] = []
    if kind == "feed":
        nodes = children(root, "entry")
        for node in nodes:
            item = parse_entry(node, atom_link(node))
            if item:
                entries.append(item)
        return entries
    channel = child(root, "channel")
    if channel is None:
        channel = root
    for node in children(channel, "item"):
        item = parse_entry(node, rss_link(node))
        if item:
            entries.append(item)
    return entries


def load_xml(payload: bytes) -> ET.Element:
    attempts = [payload]
    text = payload.decode("utf-8", errors="replace")
    text = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", text)
    attempts.append(text.encode("utf-8"))
    attempts.append(BARE_AMP_RE.sub("&amp;", text).encode("utf-8"))
    last_error: Exception | None = None
    for candidate in attempts:
        try:
            return ET.fromstring(candidate)
        except ET.ParseError as error:
            last_error = error
    raise last_error or ET.ParseError("unreadable feed")


def looks_like_feed(payload: bytes) -> bool:
    head = payload[:800].lstrip().lower()
    return head.startswith(b"<?xml") or head.startswith(b"<rss") or head.startswith(b"<feed") or b"<rss" in head or b"<feed" in head


def fetch_bytes(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("feed is larger than 5 MB")
    if not looks_like_feed(payload):
        raise ValueError("response is not an RSS or Atom feed")
    return payload


def fetch_with_retries(url: str) -> bytes:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            return fetch_bytes(url)
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code not in {429, 500, 502, 503, 504}:
                raise
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            last_error = error
        time.sleep(1.2 * (attempt + 1))
    raise last_error or RuntimeError("fetch failed")


def is_arageek_tech(item: dict) -> bool:
    categories = " ".join(item.get("categories") or [])
    folded = normalize_ar(categories)
    if "تك" in folded or "ai" in folded or "tech" in folded:
        return True
    return "/tech/" in item.get("url", "")


def source_items(source: dict) -> tuple[list[dict], str | None]:
    payload = fetch_with_retries(source["feed"])
    parsed = parse_feed(payload)
    if source.get("tech_only"):
        parsed = [item for item in parsed if is_arageek_tech(item)]
    parsed.sort(key=lambda item: item["published_at"], reverse=True)
    selected = parsed[:PER_SOURCE_LIMIT]
    stories = []
    for item in selected:
        stories.append(
            {
                "title": item["title"],
                "summary": item["summary"],
                "url": item["url"],
                "source_id": source["id"],
                "source": source["name"],
                "source_ar": source["name_ar"],
                "lang": source["lang"],
                "published_at": item["published_at"],
            }
        )
    return stories, None


def build_digest() -> dict:
    all_items: list[dict] = []
    sources_meta = []
    for source in SOURCES:
        try:
            stories, _ = source_items(source)
            error = None if stories else "no tech items"
            ok = bool(stories)
        except Exception as error_value:  # noqa: BLE001 - one bad feed must not stop the digest
            stories = []
            ok = False
            message = str(error_value).strip() or error_value.__class__.__name__
            if isinstance(error_value, urllib.error.HTTPError):
                message = f"HTTP {error_value.code}"
            error = message.splitlines()[0][:180]
            print(f"FAIL {source['id']}: {error}", file=sys.stderr)
        print(f"{source['id']}: {len(stories)} items" + ("" if ok else f" ({error})"))
        sources_meta.append(
            {
                "id": source["id"],
                "name": source["name"],
                "name_ar": source["name_ar"],
                "lang": source["lang"],
                "site": source["site"],
                "ok": ok,
                "count": len(stories),
                "error": error,
            }
        )
        all_items.extend(stories)

    all_items.sort(key=lambda item: (item["published_at"], item["source_id"], item["url"]), reverse=True)
    deduped: list[dict] = []
    seen: set[str] = set()
    for item in all_items:
        key = dedupe_key(item["url"])
        if key in seen:
            continue
        seen.add(key)
        digest_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
        deduped.append({"id": digest_id, **item})

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"generated_at": now, "sources": sources_meta, "items": deduped}


def signature(payload: dict) -> str:
    body = {"sources": payload.get("sources"), "items": payload.get("items")}
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_output(payload: dict, output: Path) -> bool:
    if output.exists():
        try:
            previous = json.loads(output.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = None
        if isinstance(previous, dict) and signature(previous) == signature(payload):
            print(f"Unchanged: {output} ({len(payload['items'])} items)")
            return False
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    output.write_text(text, encoding="utf-8")
    print(f"Wrote {len(payload['items'])} items to {output}")
    return True


def main() -> int:
    output = DEFAULT_OUTPUT
    if len(sys.argv) > 1:
        output = Path(sys.argv[1]).resolve()
    payload = build_digest()
    if not payload["items"]:
        print("No items fetched; existing news.json was left in place.", file=sys.stderr)
        return 1
    write_output(payload, output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
