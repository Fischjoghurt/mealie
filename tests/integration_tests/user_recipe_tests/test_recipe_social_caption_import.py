"""Bulk import of an Instagram link goes through the caption strategy like the single import does."""

import pytest
from fastapi.testclient import TestClient

from mealie.services.recipe.recipe_data_service import RecipeDataService
from tests.utils import api_routes
from tests.utils.fixture_schemas import TestUser
from tests.utils.social_caption import REEL_URL, instagram_page, serve

CAPTION = """Ofenkartoffeln vom Blech

Zutaten (für 4 Personen):
• 1 kg Kartoffeln
• 2 EL Öl
• 1 TL Salz

Zubereitung:
1. Kartoffeln waschen und vierteln.
2. Mit Öl und Salz mischen und 30 Minuten backen."""


def _recipe_parts(recipe: dict) -> dict:
    return {
        "name": recipe["name"],
        "description": recipe["description"],
        "recipeYield": recipe["recipeYield"],
        "recipeServings": recipe["recipeServings"],
        "ingredients": [(i["title"], i["note"]) for i in recipe["recipeIngredient"]],
        "steps": [(s["title"], s["text"]) for s in recipe["recipeInstructions"]],
        "notes": [(n["title"], n["text"]) for n in recipe["notes"]],
        "orgURL": recipe["orgURL"],
    }


def test_bulk_import_of_an_instagram_link_matches_the_single_import(
    api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch
):
    async def mock_scrape_image(*_):
        return "TEST_IMAGE"

    monkeypatch.setattr(RecipeDataService, "scrape_image", mock_scrape_image)
    serve(monkeypatch, instagram_page("chef.max", CAPTION), REEL_URL)

    response = api_client.post(api_routes.recipes_create_url, json={"url": REEL_URL}, headers=unique_user.token)
    assert response.status_code == 201
    slug = response.json()
    single = api_client.get(api_routes.recipes_slug(slug), headers=unique_user.token).json()
    # free the name and slug, so the bulk import gets the same ones
    assert api_client.delete(api_routes.recipes_slug(slug), headers=unique_user.token).status_code == 200

    response = api_client.post(
        api_routes.recipes_create_url_bulk, json={"imports": [{"url": REEL_URL}]}, headers=unique_user.token
    )
    assert response.status_code == 202
    bulk = api_client.get(api_routes.recipes_slug(slug), headers=unique_user.token).json()

    assert [i["note"] for i in single["recipeIngredient"]] == ["1 kg Kartoffeln", "2 EL Öl", "1 TL Salz"]
    assert _recipe_parts(bulk) == _recipe_parts(single)
