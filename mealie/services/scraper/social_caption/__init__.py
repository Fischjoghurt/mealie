"""Turn the caption of a social media post into a recipe, without AI.

`platforms` finds the platform of a URL and reads the post's caption from the page, without the platform's envelope;
`caption_parser` splits the caption into recipe parts. See GLOSSARY.md and docs/adr/0001.
"""

from .caption_parser import Ingredient, Note, ParsedRecipe, Step, parse_caption, recipe_name
from .platforms import PLATFORMS, SocialPlatform, SocialPost, find_platform

__all__ = [
    "PLATFORMS",
    "Ingredient",
    "Note",
    "ParsedRecipe",
    "SocialPlatform",
    "SocialPost",
    "Step",
    "find_platform",
    "parse_caption",
    "recipe_name",
]
