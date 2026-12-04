import json
from collections.abc import Callable
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from mealie.lang.providers import get_locale_provider
from mealie.schema.recipe import RecipeOut
from mealie.services.scraper import import_hook

HOOK_URL = "http://hook.test/import"

_RealAsyncClient = httpx.AsyncClient


def _recipe() -> RecipeOut:
    return RecipeOut(
        id=uuid4(),
        slug="pasta",
        name="Pasta",
        org_url="https://www.instagram.com/reel/abc/",
        group_id=uuid4(),
        household_id=uuid4(),
        user_id=uuid4(),
    )


def _configure(monkeypatch: pytest.MonkeyPatch, url: str | None = HOOK_URL, timeout: int = 5) -> None:
    settings = SimpleNamespace(RECIPE_IMPORT_HOOK_URL=url, RECIPE_IMPORT_HOOK_TIMEOUT=timeout)
    monkeypatch.setattr(import_hook, "get_app_settings", lambda: settings)


def _serve(monkeypatch: pytest.MonkeyPatch, handler: Callable[[httpx.Request], httpx.Response]) -> list[dict]:
    """Routes the hook's requests to `handler` and returns the list the request bodies are collected in."""
    seen: list[dict] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append({"url": str(request.url), "json": json.loads(request.content)})
        return handler(request)

    monkeypatch.setattr(
        import_hook.httpx,
        "AsyncClient",
        lambda **kwargs: _RealAsyncClient(transport=httpx.MockTransport(record), **kwargs),
    )
    return seen


@pytest.mark.asyncio
async def test_disabled_hook_sends_nothing(monkeypatch: pytest.MonkeyPatch):
    _configure(monkeypatch, url=None)
    seen = _serve(monkeypatch, lambda _: httpx.Response(200, json={"status": "updated"}))

    assert await import_hook.run_import_hook(_recipe(), get_locale_provider()) is None
    assert seen == []


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["updated", "skipped"])
async def test_success_returns_no_warning_and_sends_recipe(monkeypatch: pytest.MonkeyPatch, status: str):
    _configure(monkeypatch)
    seen = _serve(monkeypatch, lambda _: httpx.Response(200, json={"status": status}))
    recipe = _recipe()
    progress: list[str] = []

    async def on_progress(message: str) -> None:
        progress.append(message)

    assert await import_hook.run_import_hook(recipe, get_locale_provider(), on_progress) is None
    assert seen == [
        {
            "url": HOOK_URL,
            "json": {
                "slug": "pasta",
                "id": str(recipe.id),
                "orgURL": "https://www.instagram.com/reel/abc/",
                "groupId": str(recipe.group_id),
                "householdId": str(recipe.household_id),
            },
        }
    ]
    assert progress == [get_locale_provider().t("recipe.create-progress.running-import-hook")]


@pytest.mark.asyncio
async def test_failed_status_returns_hook_message(monkeypatch: pytest.MonkeyPatch):
    _configure(monkeypatch)
    _serve(monkeypatch, lambda _: httpx.Response(200, json={"status": "failed", "message": "Mealie-API: 401"}))

    warning = await import_hook.run_import_hook(_recipe(), get_locale_provider())

    assert warning == get_locale_provider().t("recipe.import-errors.import-hook-failed", error="Mealie-API: 401")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response", "expected_error"),
    [
        (httpx.Response(500, json={"message": "boom"}), "boom"),
        (httpx.Response(502, text="Bad Gateway"), "HTTP 502"),
    ],
)
async def test_error_status_returns_warning(
    monkeypatch: pytest.MonkeyPatch, response: httpx.Response, expected_error: str
):
    _configure(monkeypatch)
    _serve(monkeypatch, lambda _: response)

    warning = await import_hook.run_import_hook(_recipe(), get_locale_provider())

    assert warning == get_locale_provider().t("recipe.import-errors.import-hook-failed", error=expected_error)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("exc", "expected_error"),
    [
        (httpx.ConnectError("refused"), "ConnectError"),
        (httpx.ReadTimeout("slow"), "timeout after 5s"),
    ],
)
async def test_unreachable_hook_returns_warning(monkeypatch: pytest.MonkeyPatch, exc: Exception, expected_error: str):
    _configure(monkeypatch)

    def fail(_: httpx.Request) -> httpx.Response:
        raise exc

    _serve(monkeypatch, fail)

    warning = await import_hook.run_import_hook(_recipe(), get_locale_provider())

    assert warning == get_locale_provider().t("recipe.import-errors.import-hook-failed", error=expected_error)
