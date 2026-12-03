"""Caption strategy: Instagram posts become recipes without AI.

Every test goes through `RecipeScraper.scrape()` with a faked page fetch, so it runs the real chain of strategy
selection, FlareSolverr retry, fallbacks and cleaner. Captions are invented or taken from the mealie-insta-parser
test cases; none is a real post.
"""

import html
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

import mealie.services.scraper.recipe_scraper as recipe_scraper_module
from mealie.lang.providers import get_all_translations, get_locale_provider
from mealie.pkgs.safehttp.fetch import FetchResult
from mealie.schema.openai.recipe import OpenAIRecipe, OpenAIRecipeIngredient, OpenAIRecipeInstruction
from mealie.schema.recipe.recipe import RecipeDraft
from mealie.services.openai import OpenAIService, transcription
from mealie.services.scraper.recipe_scraper import RecipeScraper
from mealie.services.scraper.scraped_extras import ScrapedExtras
from mealie.services.scraper.scraper_strategies import RecipeScraperOpenAI

REEL_URL = "https://www.instagram.com/reel/C0ffee123/"
IMAGE_URL = "https://cdn.example.com/thumbnail.jpg"


def instagram_page(account: str, caption: str, *, german: bool = False) -> str:
    """A minimal Instagram post page: only the OpenGraph tags, with Instagram's real envelope around the caption."""
    title = f'{account} on Instagram: "{caption[:40]}"'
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


def _no_ai_repos() -> MagicMock:
    repos = MagicMock()
    repos.scoped_group_id = None  # no group settings: no AI strategy, no enrichment
    return repos


def _ai_repos(*, audio: bool) -> MagicMock:
    settings = MagicMock()
    settings.ai_enabled = True
    settings.audio_provider_enabled = audio
    settings.enrich_non_ai_imports_enabled = False
    repos = MagicMock()
    repos.group_ai_provider_settings.get_one.return_value = settings
    return repos


def _serve(monkeypatch: pytest.MonkeyPatch, page: str, landing_url: str) -> list[str]:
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


async def _import(
    monkeypatch: pytest.MonkeyPatch,
    caption: str,
    url: str = REEL_URL,
    *,
    landing_url: str | None = None,
    locale: str = "en-US",
    repos: MagicMock | None = None,
    german_envelope: bool = False,
) -> RecipeDraft:
    _serve(monkeypatch, instagram_page("chef.max", caption, german=german_envelope), landing_url or url)
    scraper = RecipeScraper(repos or _no_ai_repos(), get_locale_provider(locale))
    recipe, _ = await scraper.scrape(url)
    assert recipe is not None
    return recipe


def _ingredients(recipe: RecipeDraft) -> list[str | None]:
    return [ingredient.note for ingredient in recipe.recipe_ingredient]


def _steps(recipe: RecipeDraft) -> list[str]:
    return [step.text for step in recipe.recipe_instructions or []]


def _notes(recipe: RecipeDraft) -> list[tuple[str, str]]:
    return [(note.title, note.text) for note in recipe.notes or []]


PLACEHOLDER_INGREDIENTS = ["Could not detect ingredients"]

GERMAN_PASTA = """Die cremigste One-Pot-Pasta 🍝 in nur 15 Minuten!

🛒 Zutaten (für 2 Personen):
• 250 g Spaghetti
• 1 Zwiebel
• 2 Knoblauchzehen
• 200 ml Sahne
• 1 Prise Salz
• Parmesan

👩‍🍳 Zubereitung:
1️⃣ Zwiebel und Knoblauch fein hacken.
2️⃣ Alles mit 500 ml Wasser in einen Topf geben und aufkochen.
3️⃣ 10 Min. köcheln lassen, dabei regelmäßig rühren.

💡 Tipp: Mit frischem Basilikum servieren.

Folgt mir für mehr Rezepte! 💛
#pasta #onepot #rezept"""

ENGLISH_TOFU = (
    "Garlic Tofu Sandwich\n\nIngredients\n\n"
    "For the Tofu: 1 block tofu, pressed 1 cup all-purpose flour Salt, to taste\n"
    "For the Sandwich: Burger buns Pickles\n\n"
    "Instructions\n\nPress the tofu and cut it into pieces.\n\n"
    "Save the cut-off tofu pieces for other recipes.\n\n"
    "Fry the tofu until golden.\n\nSave this for later! #tofu #vegan"
)


@pytest.mark.asyncio
async def test_german_caption_with_headers_becomes_recipe(monkeypatch: pytest.MonkeyPatch):
    recipe = await _import(monkeypatch, GERMAN_PASTA)

    assert recipe.name == "Die cremigste One-Pot-Pasta in nur 15 Minuten"
    assert recipe.description == "Die cremigste One-Pot-Pasta in nur 15 Minuten!"
    assert _ingredients(recipe) == [
        "250 g Spaghetti",
        "1 Zwiebel",
        "2 Knoblauchzehen",
        "200 ml Sahne",
        "1 Prise Salz",
        "Parmesan",
    ]
    assert _steps(recipe) == [
        "Zwiebel und Knoblauch fein hacken.",
        "Alles mit 500 ml Wasser in einen Topf geben und aufkochen.",
        "10 Min. köcheln lassen, dabei regelmäßig rühren.",
    ]
    assert recipe.recipe_servings == 2
    assert _notes(recipe) == [
        ("Tipp", "Mit frischem Basilikum servieren."),
        ("Original Caption", GERMAN_PASTA),
    ]
    assert recipe.image == IMAGE_URL
    assert recipe.org_url == REEL_URL
    assert recipe.tags == []


@pytest.mark.asyncio
async def test_english_caption_with_line_separators_and_sections(monkeypatch: pytest.MonkeyPatch):
    recipe = await _import(monkeypatch, ENGLISH_TOFU)

    assert recipe.name == "Garlic Tofu Sandwich"
    assert recipe.description == "Garlic Tofu Sandwich"
    assert [(i.title, i.note) for i in recipe.recipe_ingredient] == [
        ("For the Tofu", "1 block tofu, pressed"),
        (None, "1 cup all-purpose flour"),
        (None, "Salt, to taste"),
        ("For the Sandwich", "Burger buns"),
        (None, "Pickles"),
    ]
    assert _steps(recipe) == [
        "Press the tofu and cut it into pieces.",
        "Save the cut-off tofu pieces for other recipes.",
        "Fry the tofu until golden.",
    ]
    assert recipe.tags == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://www.instagram.com/p/C0ffee123/",
        "https://www.instagram.com/reel/C0ffee123/",
        "https://www.instagram.com/reels/C0ffee123/",
        "https://www.instagram.com/reel/C0ffee123/?igsh=MTc4MmM1YmI2Ng==",
        "https://www.instagram.com/p/C0ffee123/?jplx=abc&img_index=1",
        "https://instagram.com/reel/C0ffee123/",
    ],
)
async def test_every_instagram_link_form_goes_through_the_caption(monkeypatch: pytest.MonkeyPatch, url: str):
    recipe = await _import(monkeypatch, GERMAN_PASTA, url)

    assert _ingredients(recipe)[:2] == ["250 g Spaghetti", "1 Zwiebel"]
    assert recipe.org_url == url


@pytest.mark.asyncio
async def test_short_link_landing_on_instagram_goes_through_the_caption(monkeypatch: pytest.MonkeyPatch):
    share_url = "https://share.example.com/abc"
    recipe = await _import(monkeypatch, GERMAN_PASTA, share_url, landing_url=REEL_URL)

    assert _ingredients(recipe)[0] == "250 g Spaghetti"
    assert recipe.org_url == share_url


@pytest.mark.asyncio
@pytest.mark.parametrize("german_envelope", [False, True])
async def test_envelope_appears_nowhere_in_the_recipe(monkeypatch: pytest.MonkeyPatch, german_envelope: bool):
    recipe = await _import(monkeypatch, GERMAN_PASTA, german_envelope=german_envelope)

    dumped = recipe.model_dump_json()
    for envelope_part in ("1,234", "1.234", "likes", "56 comments", "Kommentare", "chef.max", "2024", "„", "“"):
        assert envelope_part not in dumped
    assert recipe.notes is not None
    assert recipe.notes[-1].text == GERMAN_PASTA


@pytest.mark.asyncio
async def test_inline_header_lists_and_paragraph_steps(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Schnelle Pancakes!\nZutaten: 200 g Mehl, 2 Eier, 300 ml Milch, 1 EL Zucker\n"
        "Zubereitung: Alles verrühren. Pfanne erhitzen. Portionsweise ausbacken."
    )
    recipe = await _import(monkeypatch, caption)

    assert recipe.name == "Schnelle Pancakes"
    assert _ingredients(recipe) == ["200 g Mehl", "2 Eier", "300 ml Milch", "1 EL Zucker"]
    assert _steps(recipe) == ["Alles verrühren.", "Pfanne erhitzen.", "Portionsweise ausbacken."]


@pytest.mark.asyncio
async def test_times_and_servings_are_taken_over(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Ofenkartoffeln vom Blech\nZubereitungszeit: 15 Min\nBackzeit: 25 Minuten\nfür 4 Portionen\n"
        "Zutaten:\n1 kg Kartoffeln\n2 EL Öl"
    )
    recipe = await _import(monkeypatch, caption)

    assert recipe.prep_time == "15 Min"
    assert recipe.perform_time == "25 Minuten"
    assert recipe.recipe_servings == 4


@pytest.mark.asyncio
async def test_nutrition_becomes_a_note_and_counter_prefix_leaves_the_name(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Rezept 60/100 - Knusprige Bowl\n\n"
        "Zutaten für 3 Portionen\n"
        "* 300 g Reis\n"
        "* 1 Gurke\n\n"
        "Zubereitung\n"
        "1. Reis kochen.\n"
        "2. Gurke schneiden und alles anrichten.\n\n"
        "Nährwerte bei 3 Portionen:\n"
        "Kalorien: 677 kcal\n"
        "Protein: 30 g"
    )
    recipe = await _import(monkeypatch, caption)

    assert recipe.name == "Knusprige Bowl"
    assert recipe.recipe_servings == 3
    assert _steps(recipe) == ["Reis kochen.", "Gurke schneiden und alles anrichten."]
    assert _notes(recipe) == [
        ("Nährwerte bei 3 Portionen", "Kalorien: 677 kcal\nProtein: 30 g"),
        ("Original Caption", caption),
    ]


@pytest.mark.asyncio
async def test_caption_without_ingredients_gives_the_placeholder_skeleton(monkeypatch: pytest.MonkeyPatch):
    caption = "Was für ein schöner Tag am Meer! 🌊 #urlaub"
    flaresolverr_calls = _serve(monkeypatch, instagram_page("chef.max", caption), REEL_URL)

    recipe, _ = await RecipeScraper(_no_ai_repos(), get_locale_provider()).scrape(REEL_URL)

    assert recipe is not None
    assert _ingredients(recipe) == PLACEHOLDER_INGREDIENTS
    assert _steps(recipe) == ["Could not detect instructions"]
    # the caption strategy is a primary one, so a page without a recipe still gets a FlareSolverr retry
    assert flaresolverr_calls == [REEL_URL]


@pytest.mark.asyncio
async def test_other_host_with_the_same_page_is_not_parsed_from_the_caption(monkeypatch: pytest.MonkeyPatch):
    recipe = await _import(monkeypatch, GERMAN_PASTA, "https://blog.example.com/pasta")

    assert _ingredients(recipe) == PLACEHOLDER_INGREDIENTS


@pytest.mark.asyncio
async def test_lookalike_host_is_not_parsed_from_the_caption(monkeypatch: pytest.MonkeyPatch):
    recipe = await _import(monkeypatch, GERMAN_PASTA, "https://notinstagram.com/reel/C0ffee123/")

    assert _ingredients(recipe) == PLACEHOLDER_INGREDIENTS


@pytest.mark.asyncio
async def test_progress_message_comes_from_translation(monkeypatch: pytest.MonkeyPatch):
    _serve(monkeypatch, instagram_page("chef.max", GERMAN_PASTA), REEL_URL)
    messages: list[str] = []

    async def on_progress(message: str) -> None:
        messages.append(message)

    await RecipeScraper(_no_ai_repos(), get_locale_provider()).scrape(REEL_URL, on_progress=on_progress)

    assert get_all_translations("recipe.create-progress.creating-recipe-from-caption")["en-US"] in messages


@pytest.mark.asyncio
async def test_caption_note_title_follows_the_locale(monkeypatch: pytest.MonkeyPatch):
    key = "recipe.original-caption"
    english = get_all_translations(key)["en-US"]
    translated = get_all_translations(key)["de-DE"]
    # Locales other than en-US get the key from Crowdin; until then the English title stands in.
    expected = english if translated == key else translated

    recipe = await _import(monkeypatch, GERMAN_PASTA, locale="de-DE")

    assert recipe.notes is not None
    assert recipe.notes[-1].title == expected


@pytest.mark.asyncio
async def test_ai_page_import_keeps_priority_when_ai_is_enabled(monkeypatch: pytest.MonkeyPatch):
    async def mock_ai_parse(self, on_progress=None):
        return RecipeDraft(name="AI recipe", slug=""), ScrapedExtras()

    monkeypatch.setattr(RecipeScraperOpenAI, "parse", mock_ai_parse)

    recipe = await _import(monkeypatch, GERMAN_PASTA, repos=_ai_repos(audio=False))

    assert recipe.name == "AI recipe"


@pytest.mark.asyncio
async def test_video_import_keeps_priority_with_an_audio_provider(monkeypatch: pytest.MonkeyPatch):
    def mock_download_video(url: str, temp_path: Path):
        return {
            "audio": temp_path / "mealie.mp3",
            "subtitle": None,
            "title": "A reel",
            "description": "desc",
            "thumbnail_url": None,
            "transcription": "mix flour and water",
        }

    async def mock_resolve_transcription(video_data, openai_service, before_transcribe=None):
        return video_data["transcription"]

    async def mock_get_response(self, prompt, message, *args, **kwargs):
        return OpenAIRecipe(
            name="Transcribed recipe",
            description="desc",
            ingredients=[OpenAIRecipeIngredient(text="flour")],
            instructions=[OpenAIRecipeInstruction(text="mix")],
        )

    monkeypatch.setattr(transcription, "download_video", mock_download_video)
    monkeypatch.setattr(transcription, "resolve_transcription", mock_resolve_transcription)
    monkeypatch.setattr(OpenAIService, "get_response", mock_get_response)

    recipe = await _import(monkeypatch, GERMAN_PASTA, repos=_ai_repos(audio=True))

    assert recipe.name == "Transcribed recipe"
