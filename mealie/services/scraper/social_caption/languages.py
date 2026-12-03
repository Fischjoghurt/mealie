"""Keywords the caption parser looks for, one table per language.

To support another language, add a `CaptionLanguage` to `LANGUAGES`. The parser tries every table at once, so no
language detection is needed. Entries in `servings_*` and `*_time` are regex fragments; headers are plain lowercase
text.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CaptionLanguage:
    ingredient_headers: tuple[str, ...]
    """Headers that start the ingredient list, e.g. "Zutaten:"."""
    step_headers: tuple[str, ...]
    """Headers that start the instructions, e.g. "Zubereitung:"."""
    note_headers: tuple[str, ...]
    """Headers that start a note such as a tip or nutrition facts, e.g. "Tipp:"."""

    servings_lead: tuple[str, ...]
    """Words before a servings count, e.g. "für" in "für 4 Personen"."""
    servings_units: tuple[str, ...]
    """Words after a servings count, e.g. "Personen" in "für 4 Personen"."""
    servings_markers: tuple[str, ...]
    """Lead words that make a count a servings count even without a unit, e.g. "Portionen: 2"."""
    servings_units_after_count: tuple[str, ...]
    """Units that make a bare count a servings count, e.g. "3 Portionen" without a lead word."""

    prep_time: tuple[str, ...]
    """Labels of the preparation time, e.g. "Zubereitungszeit"."""
    perform_time: tuple[str, ...]
    """Labels of the cooking or baking time, e.g. "Backzeit"."""
    total_time: tuple[str, ...]
    """Labels of the total time, e.g. "Gesamtzeit"."""
    other_time: tuple[str, ...]
    """Generic time labels, recognised but not mapped to a field, e.g. "Zeit"."""


GERMAN = CaptionLanguage(
    ingredient_headers=(
        "zutaten",
        "zutatenliste",
        "einkaufsliste",
        "du brauchst",
        "ihr braucht",
        "was du brauchst",
        "das brauchst du",
    ),
    step_headers=(
        "zubereitung",
        "anleitung",
        "so geht's",
        "so gehts",
        "so geht es",
        "so wird's gemacht",
        "so wirds gemacht",
        "schritte",
        "vorgehen",
    ),
    note_headers=(
        "tipp",
        "tipps",
        "hinweis",
        "hinweise",
        "notiz",
        "notizen",
        "nährwerte",
        "naehrwerte",
        "makros",
        "pro portion",
    ),
    servings_lead=("für", "ergibt", "portionen:?"),
    servings_units=("personen", "portionen", r"pers\.?", "stück", r"stk\.?"),
    servings_markers=("portionen",),
    servings_units_after_count=("personen", "portionen"),
    prep_time=("zubereitungszeit", "vorbereitungszeit", "vorbereitung"),
    perform_time=("backzeit", "kochzeit", "garzeit"),
    total_time=("gesamtzeit", "dauer"),
    other_time=("zeit",),
)

ENGLISH = CaptionLanguage(
    ingredient_headers=(
        "ingredients",
        "ingredient list",
        "you need",
        "you will need",
        "you'll need",
        "what you need",
        "shopping list",
    ),
    step_headers=(
        "instructions",
        "instruction",
        "method",
        "directions",
        "steps",
        "preparation",
        "how to make it",
        "how to make",
    ),
    note_headers=(
        "tip",
        "tips",
        "note",
        "notes",
        "macros",
        "nutrition",
        "nutrition facts",
        "info",
        "per serving",
    ),
    servings_lead=("for", "serves", "makes", "servings:?"),
    servings_units=("servings?", "people", "portions?", "pieces?"),
    servings_markers=("serves", "servings"),
    servings_units_after_count=("servings", "portions"),
    prep_time=(r"prep(?:aration)?\s*time", "prep"),
    perform_time=(r"cook(?:ing)?\s*time", r"bake\s*time", r"baking\s*time"),
    total_time=(r"total\s*time", "total"),
    other_time=("time",),
)

LANGUAGES: tuple[CaptionLanguage, ...] = (GERMAN, ENGLISH)
