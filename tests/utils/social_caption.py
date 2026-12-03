"""Helpers for caption strategy tests: fake social media pages served to `RecipeScraper.scrape()` without network."""

import html
import json
from unittest.mock import MagicMock

import httpx
import pytest

import mealie.services.scraper.recipe_scraper as recipe_scraper_module
from mealie.lang.providers import get_locale_provider
from mealie.pkgs.safehttp.fetch import FetchResult
from mealie.schema.recipe.recipe import RecipeDraft
from mealie.services.scraper.recipe_scraper import RecipeScraper

REEL_URL = "https://www.instagram.com/reel/C0ffee123/"
TIKTOK_VIDEO_URL = "https://www.tiktok.com/@chef.max/video/7300000000000000001"
IMAGE_URL = "https://cdn.example.com/thumbnail.jpg"


def instagram_page(account: str, caption: str, *, german: bool = False, description: str | None = None) -> str:
    """
    A minimal Instagram post page: only the OpenGraph tags, with Instagram's real envelope around the caption.

    `description` replaces the whole og:description (envelope included), e.g. to serve an empty one.
    """
    title = f'{account} on Instagram: "{caption[:40]}"'
    if description is None:
        if german:
            description = f"1.234 „Gefällt mir“-Angaben, 56 Kommentare - {account} am 3. März 2024: „{caption}“"
        else:
            description = f'1,234 likes, 56 comments - {account} on March 3, 2024: "{caption}". '
    return (
        "<html><head>"
        f'<meta property="og:title" content="{html.escape(title)}">'
        f'<meta property="og:description" content="{html.escape(description)}">'
        f'<meta property="og:image" content="{IMAGE_URL}">'
        f'<meta property="og:url" content="{REEL_URL}">'
        "</head><body></body></html>"
    )


def tiktok_page(account: str, caption: str) -> str:
    """
    A minimal TikTok video page as TikTok serves it to Mealie's fetch: no OpenGraph tags, the post only in the
    rehydration JSON. `desc` holds the caption with its line breaks turned into spaces, `contents` one entry per
    line (each with a trailing space), and `shareMeta.title` reads "<name> on TikTok".
    """
    lines = caption.split("\n")
    item = {
        "id": TIKTOK_VIDEO_URL.rsplit("/", 1)[-1],
        "desc": " ".join(lines),
        "contents": [{"desc": f"{line} " if line else "", "textExtra": []} for line in lines],
        "author": {"uniqueId": account, "nickname": "Chef Max"},
        "stats": {"diggCount": 1234, "commentCount": 56},
        "video": {"cover": IMAGE_URL},
    }
    data = {
        "__DEFAULT_SCOPE__": {
            "webapp.app-context": {"language": "en"},
            "webapp.video-detail": {
                "itemInfo": {"itemStruct": item},
                "shareMeta": {"title": "Chef Max on TikTok", "desc": item["desc"]},
                "statusCode": 0,
                "statusMsg": "",
            },
        }
    }
    # TikTok writes "/" as / inside the script; escaping "<" the same way keeps "</script>" out of the payload
    payload = json.dumps(data, ensure_ascii=False).replace("/", "\\u002F").replace("<", "\\u003C")
    return (
        '<html><head><meta charset="UTF-8"><title>TikTok - Make Your Day</title></head><body>'
        f'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">{payload}</script>'
        "</body></html>"
    )


def no_ai_repos() -> MagicMock:
    repos = MagicMock()
    repos.scoped_group_id = None  # no group settings: no AI strategy, no enrichment
    return repos


def ai_repos(*, audio: bool) -> MagicMock:
    settings = MagicMock()
    settings.ai_enabled = True
    settings.audio_provider_enabled = audio
    settings.enrich_non_ai_imports_enabled = False
    repos = MagicMock()
    repos.group_ai_provider_settings.get_one.return_value = settings
    return repos


def serve(monkeypatch: pytest.MonkeyPatch, page: str, landing_url: str) -> list[str]:
    """Fake the page fetch; returns the URLs FlareSolverr was asked for."""
    flaresolverr_calls: list[str] = []

    async def mock_resilient_fetch(url: str) -> FetchResult:
        return FetchResult(page.encode(), 200, landing_url, httpx.Headers(), "utf-8", False)

    async def mock_fetch_via_flaresolverr(url: str) -> FetchResult | None:
        flaresolverr_calls.append(url)
        return None

    monkeypatch.setattr(recipe_scraper_module, "resilient_fetch", mock_resilient_fetch)
    monkeypatch.setattr(recipe_scraper_module, "fetch_via_flaresolverr", mock_fetch_via_flaresolverr)
    return flaresolverr_calls


async def scrape_page(
    monkeypatch: pytest.MonkeyPatch,
    page: str,
    url: str = REEL_URL,
    *,
    landing_url: str | None = None,
    locale: str = "en-US",
    repos: MagicMock | None = None,
) -> RecipeDraft:
    """Import `url` through `RecipeScraper.scrape()` while the fetch serves `page`."""
    serve(monkeypatch, page, landing_url or url)
    scraper = RecipeScraper(repos or no_ai_repos(), get_locale_provider(locale))
    recipe, _ = await scraper.scrape(url)
    assert recipe is not None
    return recipe


async def import_caption(
    monkeypatch: pytest.MonkeyPatch,
    caption: str,
    url: str = REEL_URL,
    *,
    landing_url: str | None = None,
    locale: str = "en-US",
    repos: MagicMock | None = None,
    german_envelope: bool = False,
) -> RecipeDraft:
    """Import an Instagram post with this caption."""
    page = instagram_page("chef.max", caption, german=german_envelope)
    return await scrape_page(monkeypatch, page, url, landing_url=landing_url, locale=locale, repos=repos)


def ingredients(recipe: RecipeDraft) -> list[str | None]:
    return [ingredient.note for ingredient in recipe.recipe_ingredient]


def titled_ingredients(recipe: RecipeDraft) -> list[tuple[str | None, str | None]]:
    return [(ingredient.note, ingredient.title) for ingredient in recipe.recipe_ingredient]


def steps(recipe: RecipeDraft) -> list[str]:
    return [step.text for step in recipe.recipe_instructions or []]


def notes(recipe: RecipeDraft) -> list[tuple[str, str]]:
    return [(note.title, note.text) for note in recipe.notes or []]


PLACEHOLDER_INGREDIENTS = ["Could not detect ingredients"]
PLACEHOLDER_STEPS = ["Could not detect instructions"]
