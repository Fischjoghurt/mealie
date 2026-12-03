"""Social media platforms whose posts carry a recipe in their caption.

Each platform knows two things: which hosts belong to it, and how to unwrap the caption from the envelope the platform
puts around it in the page's OpenGraph tags. To support another platform, add a `SocialPlatform` to `PLATFORMS`; the
caption parser itself stays the same.
"""

import html
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

_TRAILING_QUOTE_RE = re.compile(r"[\"“”«»]\s*\.?\s*$")


@dataclass(frozen=True)
class SocialPlatform:
    name: str
    hosts: tuple[str, ...]
    """Registered domains of the platform; subdomains (www., m.) match too."""
    unwrap_caption: Callable[[str, str], str]
    """(og:description, og:title) -> the caption without the platform's envelope."""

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


def _unwrap_instagram(description: str, title: str) -> str:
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


INSTAGRAM = SocialPlatform(name="Instagram", hosts=("instagram.com",), unwrap_caption=_unwrap_instagram)

PLATFORMS: tuple[SocialPlatform, ...] = (INSTAGRAM,)


def find_platform(url: str) -> SocialPlatform | None:
    """The platform the URL belongs to, or None for any other site."""
    return next((platform for platform in PLATFORMS if platform.owns(url)), None)
