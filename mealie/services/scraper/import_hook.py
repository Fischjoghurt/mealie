"""
Calls an optional, self-hosted service after a recipe was imported from the web.

The service is configured with ``RECIPE_IMPORT_HOOK_URL``. Mealie POSTs the new recipe and waits for
the answer, so the service can refine the recipe through the API (e.g. split a social media caption into
ingredients and steps) before the user sees it. The service decides itself which recipes it handles.

Request body::

    {"slug": "...", "id": "...", "orgURL": "...", "groupId": "...", "householdId": "..."}

Expected answer (any 2xx)::

    {"status": "updated" | "skipped" | "failed", "message": "optional, shown to the user on failure"}

A hook can never break an import: the recipe is already saved when it runs. Every failure (``failed``,
an error status, a timeout, an unreachable service) is returned as a warning message for the caller to
show, and nothing is raised.
"""

from collections.abc import Awaitable, Callable

import httpx

from mealie.core.config import get_app_settings
from mealie.core.root_logger import get_logger
from mealie.lang.providers import Translator
from mealie.schema.recipe import RecipeOut
from mealie.services.recipe.recipe_service import RecipeService

logger = get_logger()

HOOK_FAILED = "failed"


async def run_import_hook(
    recipe: RecipeOut,
    translator: Translator,
    on_progress: Callable[[str], Awaitable[None]] | None = None,
) -> str | None:
    """Runs the import hook for a saved recipe and returns a warning to show, or None if all went well."""

    settings = get_app_settings()
    url = settings.RECIPE_IMPORT_HOOK_URL
    if not url:
        return None

    if on_progress:
        await on_progress(translator.t("recipe.create-progress.running-import-hook"))

    payload = {
        "slug": recipe.slug,
        "id": str(recipe.id),
        "orgURL": recipe.org_url,
        "groupId": str(recipe.group_id),
        "householdId": str(recipe.household_id),
    }

    def failed(reason: str) -> str:
        return translator.t("recipe.import-errors.import-hook-failed", error=reason)

    try:
        async with httpx.AsyncClient(timeout=settings.RECIPE_IMPORT_HOOK_TIMEOUT) as client:
            resp = await client.post(url, json=payload)
    except httpx.TimeoutException:
        logger.warning(f"Import hook timed out for recipe {recipe.slug}")
        return failed(f"timeout after {settings.RECIPE_IMPORT_HOOK_TIMEOUT}s")
    except Exception as e:
        logger.exception(f"Import hook request failed for recipe {recipe.slug}")
        return failed(type(e).__name__)

    try:
        data = resp.json()
    except Exception:
        data = None
    if not isinstance(data, dict):
        data = {}

    message = data.get("message")
    message = message if isinstance(message, str) and message else None

    if not resp.is_success:
        logger.warning(f"Import hook returned HTTP {resp.status_code} for recipe {recipe.slug}: {message}")
        return failed(message or f"HTTP {resp.status_code}")

    status = data.get("status")
    logger.info(f"Import hook finished for recipe {recipe.slug}: {status} {message or ''}".rstrip())
    if status == HOOK_FAILED:
        return failed(message or HOOK_FAILED)

    return None


def reload_recipe(service: RecipeService, recipe: RecipeOut) -> RecipeOut:
    """Reads the recipe again by id after the hook ran.

    The hook changes the recipe through the API in another session. A new name gives the recipe a new
    slug, so the caller must not use the slug from before the hook. Returns the old recipe if the hook
    deleted it.
    """

    if not get_app_settings().RECIPE_IMPORT_HOOK_URL:
        return recipe

    service.repos.session.expire_all()
    try:
        return service.get_one(recipe.id)
    except Exception:
        logger.warning(f"Recipe {recipe.slug} could not be read again after the import hook")
        return recipe
