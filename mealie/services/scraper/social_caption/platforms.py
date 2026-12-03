"""Social media platforms whose posts carry a recipe in their caption.

Each platform knows two things: which hosts belong to it, and how to read the post from the page it serves, i.e. how
to unwrap the caption from the envelope the platform puts around it. To support another platform, add a
`SocialPlatform` to `PLATFORMS`; the caption parser itself stays the same.
"""

import html
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

_TRAILING_QUOTE_RE = re.compile(r"[\"“”«»]\s*\.?\s*$")


@dataclass(frozen=True)
class SocialPost:
    caption: str
    """The text the author wrote, without the platform's envelope; empty if the page holds none."""
    image: str | None = None


@dataclass(frozen=True)
class SocialPlatform:
    name: str
    hosts: tuple[str, ...]
    """Registered domains of the platform; subdomains (www., m., vm.) match too."""
    read_post: Callable[[str, Mapping[str, str]], SocialPost]
    """(page HTML, the page's OpenGraph tags by name) -> the post."""

    def owns(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == domain or host.endswith(f".{domain}") for domain in self.hosts)


# Prefix Instagram puts into og:description, e.g.
#   '1,234 likes, 56 comments - chef.max on March 3, 2024: "Caption…"'
#   '1.234 „Gefällt mir“-Angaben, 56 Kommentare - chef.max am 3. März 2024: „Caption…“'
_INSTAGRAM_DESCRIPTION_RE = re.compile(
    r"^\s*[\d.,\skKmMTsd]+\s*(?:likes?|„?gefällt mir“?-angaben|„?gefällt mir“?|mal gefällt)"
    r".*?\s[-–]\s.*?:\s*[\"„“«]",
    re.IGNORECASE | re.DOTALL,
)
# og:title, e.g. 'Chef Max on Instagram: "Caption…"'
_INSTAGRAM_TITLE_RE = re.compile(
    r"^(?P<user>.*?)\s+(?:on|auf) Instagram\s*:\s*[\"„“«](?P<rest>.*)$", re.IGNORECASE | re.DOTALL
)


def _unwrap_instagram_caption(description: str, title: str) -> str:
    """Strip likes, comments, account, date and the quotes; fall back to the og:title if the description is empty."""
    text = html.unescape(description or "").strip()
    m = _INSTAGRAM_DESCRIPTION_RE.match(text)
    if m:
        text = text[m.end() :]
        text = _TRAILING_QUOTE_RE.sub("", text)
    if not text and title:
        mt = _INSTAGRAM_TITLE_RE.match(html.unescape(title))
        if mt:
            text = _TRAILING_QUOTE_RE.sub("", mt.group("rest"))
    return text.strip()


def _read_instagram_post(page: str, og: Mapping[str, str]) -> SocialPost:
    caption = _unwrap_instagram_caption(og.get("og:description", ""), og.get("og:title", ""))
    return SocialPost(caption=caption, image=og.get("og:image") or None)


INSTAGRAM = SocialPlatform(name="Instagram", hosts=("instagram.com",), read_post=_read_instagram_post)


# TikTok serves its video pages without OpenGraph tags (the browser adds them later). The post sits in the page's
# rehydration JSON at __DEFAULT_SCOPE__["webapp.video-detail"]["itemInfo"]["itemStruct"]: `desc` is the caption with
# its line breaks turned into spaces, `contents` holds one {"desc": line} per caption line, each with a trailing
# space, and `video.cover` is the thumbnail. `shareMeta.title` ("<name> on TikTok") is not used: the recipe name
# comes from the caption.
_TIKTOK_DATA_RE = re.compile(
    r'<script[^>]*\bid="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(?P<json>.*?)</script>', re.DOTALL
)


def _tiktok_item(page: str) -> dict[str, Any]:
    match = _TIKTOK_DATA_RE.search(page)
    if not match:
        return {}
    try:
        item = json.loads(match.group("json"))["__DEFAULT_SCOPE__"]["webapp.video-detail"]["itemInfo"]["itemStruct"]
    except ValueError, KeyError, TypeError:
        return {}
    return item if isinstance(item, dict) else {}


def _read_tiktok_post(page: str, og: Mapping[str, str]) -> SocialPost:
    """Rebuild the caption's lines from `contents`; fall back to the one-line `desc`."""
    item = _tiktok_item(page)
    lines = [str(part.get("desc", "")).rstrip() for part in item.get("contents") or [] if isinstance(part, dict)]
    caption = "\n".join(lines).strip() or str(item.get("desc", "")).strip()
    cover = (item.get("video") or {}).get("cover")
    return SocialPost(caption=caption, image=cover if isinstance(cover, str) and cover else None)


TIKTOK = SocialPlatform(name="TikTok", hosts=("tiktok.com",), read_post=_read_tiktok_post)

PLATFORMS: tuple[SocialPlatform, ...] = (INSTAGRAM, TIKTOK)


def find_platform(url: str) -> SocialPlatform | None:
    """The platform the URL belongs to, or None for any other site."""
    return next((platform for platform in PLATFORMS if platform.owns(url)), None)
