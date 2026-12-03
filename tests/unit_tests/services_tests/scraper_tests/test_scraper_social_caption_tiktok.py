"""Caption strategy: TikTok videos become recipes without AI.

Every test goes through `RecipeScraper.scrape()` with a faked page fetch. The pages copy the shape TikTok serves to
Mealie's fetch (see `tiktok_page`); the captions are invented.
"""

import pytest

from mealie.lang.providers import get_locale_provider
from mealie.services.scraper.recipe_scraper import RecipeScraper
from tests.utils.social_caption import (
    IMAGE_URL,
    PLACEHOLDER_INGREDIENTS,
    PLACEHOLDER_STEPS,
    TIKTOK_VIDEO_URL,
    ingredients,
    no_ai_repos,
    notes,
    scrape_page,
    serve,
    steps,
    tiktok_page,
)

LEMON_ORZO = """Creamy lemon orzo in 20 minutes 🍋

Ingredients (serves 2):
- 200 g orzo
- 1 lemon
- 2 garlic cloves
- 500 ml vegetable stock
- 40 g parmesan

Method:
1. Fry the garlic in a little oil.
2. Add the orzo and stock and simmer for 12 minutes.
3. Stir in lemon zest, juice and parmesan.

#orzo #easyrecipe #dinnerideas"""


@pytest.mark.asyncio
async def test_tiktok_caption_becomes_recipe(monkeypatch: pytest.MonkeyPatch):
    recipe = await scrape_page(monkeypatch, tiktok_page("chef.max", LEMON_ORZO), TIKTOK_VIDEO_URL)

    assert recipe.name == "Creamy lemon orzo in 20 minutes"
    assert ingredients(recipe) == [
        "200 g orzo",
        "1 lemon",
        "2 garlic cloves",
        "500 ml vegetable stock",
        "40 g parmesan",
    ]
    assert steps(recipe) == [
        "Fry the garlic in a little oil.",
        "Add the orzo and stock and simmer for 12 minutes.",
        "Stir in lemon zest, juice and parmesan.",
    ]
    assert recipe.recipe_servings == 2
    assert notes(recipe) == [("Original Caption", LEMON_ORZO)]
    assert recipe.image == IMAGE_URL
    assert recipe.org_url == TIKTOK_VIDEO_URL
    assert recipe.tags == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://www.tiktok.com/@chef.max/video/7300000000000000001",
        "https://www.tiktok.com/@chef.max/video/7300000000000000001?is_from_webapp=1&sender_device=pc",
        "https://www.tiktok.com/@chef.max/video/7300000000000000001?lang=de-DE",
        "https://m.tiktok.com/@chef.max/video/7300000000000000001",
        "https://tiktok.com/@chef.max/video/7300000000000000001",
    ],
)
async def test_every_tiktok_link_form_goes_through_the_caption(monkeypatch: pytest.MonkeyPatch, url: str):
    recipe = await scrape_page(monkeypatch, tiktok_page("chef.max", LEMON_ORZO), url)

    assert ingredients(recipe)[:2] == ["200 g orzo", "1 lemon"]
    assert recipe.org_url == url


@pytest.mark.asyncio
@pytest.mark.parametrize("short_url", ["https://vm.tiktok.com/ZMabc123/", "https://vt.tiktok.com/ZSabc123/"])
async def test_short_link_redirecting_to_the_video_goes_through_the_caption(
    monkeypatch: pytest.MonkeyPatch, short_url: str
):
    page = tiktok_page("chef.max", LEMON_ORZO)
    recipe = await scrape_page(monkeypatch, page, short_url, landing_url=TIKTOK_VIDEO_URL)

    assert ingredients(recipe)[0] == "200 g orzo"
    assert recipe.org_url == short_url


@pytest.mark.asyncio
async def test_envelope_appears_nowhere_in_the_recipe(monkeypatch: pytest.MonkeyPatch):
    recipe = await scrape_page(monkeypatch, tiktok_page("chef.max", LEMON_ORZO), TIKTOK_VIDEO_URL)

    dumped = recipe.model_dump_json(exclude={"org_url"})
    for envelope_part in ("on TikTok", "Chef Max", "chef.max", "1234", "Make Your Day", "u002F", "__DEFAULT_SCOPE__"):
        assert envelope_part not in dumped
    assert recipe.notes is not None
    assert recipe.notes[-1].text == LEMON_ORZO


@pytest.mark.asyncio
async def test_caption_without_ingredients_gives_the_placeholder_skeleton(monkeypatch: pytest.MonkeyPatch):
    caption = "Sunday vibes at the market 🌞 #weekend"
    page = tiktok_page("chef.max", caption)

    recipe = await scrape_page(monkeypatch, page, TIKTOK_VIDEO_URL)

    # TikTok pages carry no OpenGraph tags, so the skeleton is built from the caption instead
    assert ingredients(recipe) == PLACEHOLDER_INGREDIENTS
    assert steps(recipe) == PLACEHOLDER_STEPS
    assert recipe.name == "Sunday vibes at the market"
    assert recipe.description == caption
    assert recipe.image == IMAGE_URL
    assert recipe.org_url == TIKTOK_VIDEO_URL


@pytest.mark.asyncio
async def test_page_without_the_video_data_gives_no_recipe(monkeypatch: pytest.MonkeyPatch):
    serve(monkeypatch, "<html><head><title>TikTok - Make Your Day</title></head><body></body></html>", TIKTOK_VIDEO_URL)

    recipe, _ = await RecipeScraper(no_ai_repos(), get_locale_provider()).scrape(TIKTOK_VIDEO_URL)

    assert recipe is None


@pytest.mark.asyncio
async def test_name_falls_back_to_the_first_caption_line(monkeypatch: pytest.MonkeyPatch):
    # "Orzo" alone is too short for a name line, and the next line is already the ingredient header
    caption = "Orzo 🍋\nIngredients: 200 g orzo, 1 lemon, 40 g parmesan\nMethod: Cook everything and serve."
    recipe = await scrape_page(monkeypatch, tiktok_page("chef.max", caption), TIKTOK_VIDEO_URL)

    assert ingredients(recipe) == ["200 g orzo", "1 lemon", "40 g parmesan"]
    assert recipe.name == "Orzo"
