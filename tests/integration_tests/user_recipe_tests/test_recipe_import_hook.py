import json
from collections.abc import Awaitable, Callable

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from mealie.db.db_setup import session_context
from mealie.lang.providers import Translator
from mealie.repos.all_repositories import get_repositories
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.recipe import RecipeOut
from mealie.schema.recipe.recipe import RecipeDraft, create_recipe_slug
from mealie.schema.reports.reports import ReportSummaryStatus
from mealie.services.recipe.recipe_data_service import RecipeDataService
from mealie.services.scraper import recipe_bulk_scraper
from mealie.services.scraper.scraped_extras import ScrapedExtras
from mealie.services.scraper.scraper_strategies import RecipeScraperPackage
from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser
from tests.utils.helpers import parse_sse_events


def _ld_json(name: str) -> str:
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": name,
            "recipeIngredient": ["1 apple"],
            "recipeInstructions": ["Slice the apple."],
        }
    )


def _fake_hook(warning: str | None, seen: list[str]) -> Callable[..., Awaitable[str | None]]:
    async def hook(
        recipe: RecipeOut, translator: Translator, on_progress: Callable[[str], Awaitable[None]] | None = None
    ) -> str | None:
        seen.append(recipe.slug)
        if on_progress:
            await on_progress("hook running")
        return warning

    return hook


def _import_stream(api_client: TestClient, user: TestUser, name: str) -> list[dict]:
    response = api_client.post(
        api_routes.recipes_create_html_or_json_stream,
        json={"data": _ld_json(name)},
        headers=user.token,
    )
    assert response.status_code == 200
    return parse_sse_events(response.text)


def test_import_hook_warning_is_sent_with_done(api_client: TestClient, unique_user: TestUser, monkeypatch: MonkeyPatch):
    monkeypatch.setattr(RecipeDataService, "scrape_image", lambda *_: "TEST_IMAGE")
    seen: list[str] = []
    monkeypatch.setattr("mealie.routes.recipe.recipe_crud_routes.run_import_hook", _fake_hook("parser failed", seen))

    events = _import_stream(api_client, unique_user, name := random_string())

    done = next(e for e in events if e["event"] == "done")
    slug = done["data"]["slug"]
    assert done["data"]["warnings"] == ["parser failed"]
    assert seen == [slug]
    assert any(e["event"] == "progress" and e["data"]["message"] == "hook running" for e in events)
    # the recipe is kept although the hook failed
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=unique_user.token)
    assert recipe.status_code == 200
    assert recipe.json()["name"] == name


def test_import_hook_success_sends_no_warning(api_client: TestClient, unique_user: TestUser, monkeypatch: MonkeyPatch):
    monkeypatch.setattr(RecipeDataService, "scrape_image", lambda *_: "TEST_IMAGE")
    seen: list[str] = []
    monkeypatch.setattr("mealie.routes.recipe.recipe_crud_routes.run_import_hook", _fake_hook(None, seen))

    events = _import_stream(api_client, unique_user, random_string())

    done = next(e for e in events if e["event"] == "done")
    assert done["data"]["warnings"] == []
    assert seen == [done["data"]["slug"]]


def test_done_event_has_the_slug_of_a_recipe_the_hook_renamed(
    api_client: TestClient, unique_user: TestUser, monkeypatch: MonkeyPatch
):
    monkeypatch.setattr(RecipeDataService, "scrape_image", lambda *_: "TEST_IMAGE")
    monkeypatch.setattr(
        "mealie.services.scraper.import_hook.get_app_settings",
        lambda: type("Settings", (), {"RECIPE_IMPORT_HOOK_URL": "http://hook.test/import"})(),
    )
    new_name = random_string()

    async def rename(recipe: RecipeOut, *_args, **_kwargs) -> str | None:
        # like an external service: own session, own commit
        with session_context() as session:
            repos = get_repositories(session, group_id=recipe.group_id, household_id=recipe.household_id)
            repos.recipes.patch(recipe.slug, {"name": new_name, "slug": create_recipe_slug(new_name)})
        return None

    monkeypatch.setattr("mealie.routes.recipe.recipe_crud_routes.run_import_hook", rename)

    events = _import_stream(api_client, unique_user, random_string())

    done = next(e for e in events if e["event"] == "done")
    assert done["data"]["slug"] == create_recipe_slug(new_name)
    recipe = api_client.get(api_routes.recipes_slug(done["data"]["slug"]), headers=unique_user.token)
    assert recipe.status_code == 200
    assert recipe.json()["name"] == new_name


def test_bulk_import_reports_import_hook_failure(
    api_client: TestClient, unique_user: TestUser, monkeypatch: MonkeyPatch
):
    monkeypatch.setattr(RecipeDataService, "scrape_image", lambda *_: "TEST_IMAGE")
    name = random_string()
    html = RecipeScraperPackage.ld_json_to_html(_ld_json(name))
    create_from_html = recipe_bulk_scraper.create_from_html

    async def scrape(
        url: str, repos: AllRepositories, translator: Translator
    ) -> tuple[RecipeDraft, ScrapedExtras | None]:
        return await create_from_html(url, repos, translator, html)

    seen: list[str] = []
    monkeypatch.setattr(recipe_bulk_scraper, "create_from_html", scrape)
    monkeypatch.setattr(recipe_bulk_scraper, "run_import_hook", _fake_hook("parser failed", seen))

    response = api_client.post(
        api_routes.recipes_create_url_bulk,
        json={"imports": [{"url": "https://example.com/recipe"}]},
        headers=unique_user.token,
    )
    assert response.status_code == 202
    report_id = response.json()["reportId"]

    assert len(seen) == 1
    recipe = api_client.get(api_routes.recipes_slug(seen[0]), headers=unique_user.token)
    assert recipe.status_code == 200

    report = api_client.get(api_routes.groups_reports_item_id(report_id), headers=unique_user.token).json()
    assert report["status"] == ReportSummaryStatus.failure
    assert [(e["success"], e["exception"]) for e in report["entries"]] == [(False, "parser failed")]
