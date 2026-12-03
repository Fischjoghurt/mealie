"""Turn the caption of a social media post into a recipe, without AI.

`platforms` finds the platform of a URL and unwraps the caption from the page's OpenGraph tags;
`caption_parser` splits the caption into recipe parts. See GLOSSARY.md and docs/adr/0001.
"""

from .caption_parser import Ingredient, ParsedRecipe, Step, parse_caption
from .platforms import PLATFORMS, SocialPlatform, find_platform

__all__ = ["PLATFORMS", "Ingredient", "ParsedRecipe", "SocialPlatform", "Step", "find_platform", "parse_caption"]
