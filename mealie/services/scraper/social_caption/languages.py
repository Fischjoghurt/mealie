"""Keywords the caption parser looks for, one JSON file per language in `locales/`.

To support another language, add a file `locales/<locale>.json` with the same keys as `locales/en-US.json`. The
parser tries every language at once, so no language detection is needed. Each file has two groups: `words` holds
plain lowercase text, `regex` holds regex fragments (case is ignored when matching). Files load in file-name order.

The files are data for the parser, not texts for users, so Crowdin does not manage them.
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"

REGEX_FIELDS = frozenset(
    {
        "servings_lead",
        "servings_units",
        "servings_markers",
        "servings_units_after_count",
        "prep_time",
        "perform_time",
        "total_time",
        "other_time",
        "promo_patterns",
    }
)
"""Fields whose entries are regex fragments; they live in the `regex` group of a language file."""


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

    header_qualifiers: tuple[str, ...]
    """Words that start a qualifier after a header, e.g. "für" in "Zutaten für 2 Personen:"."""
    units: tuple[str, ...]
    """Units of measure after an amount, e.g. "EL" in "2 EL Öl"; plain lowercase text."""
    number_words: tuple[str, ...]
    """Words that stand in for an amount, e.g. "eine" in "eine Zwiebel"."""
    qtyless_starts: tuple[str, ...]
    """Words that start an ingredient without an amount inside a run-on list, e.g. "Salz"."""
    no_split_after: tuple[str, ...]
    """Words after which a number belongs to the item before, e.g. "in" in "Pilze in 2 Clustern"."""
    step_verbs: tuple[str, ...]
    """Verbs and sequence words that mark a line as an instruction, e.g. "backen" or "dann"."""
    promo_patterns: tuple[str, ...]
    """Regexes of promotional lines, e.g. "Folgt mir für mehr Rezepte"; matched against the lowercase line."""

    @classmethod
    def from_file(cls, path: Path) -> CaptionLanguage:
        """Read one language file; raise `ValueError` if a key is missing or unknown."""
        data = json.loads(path.read_text(encoding="utf-8"))
        word_fields = {f.name for f in fields(cls)} - REGEX_FIELDS
        for group, expected in (("words", word_fields), ("regex", REGEX_FIELDS)):
            keys = set(data.get(group, {}))
            if keys != expected:
                raise ValueError(
                    f"{path.name}, group {group!r}: missing keys {sorted(expected - keys)}, "
                    f"unknown keys {sorted(keys - expected)}"
                )
        entries = {**data["words"], **data["regex"]}
        return cls(**{name: tuple(values) for name, values in entries.items()})


def load_languages(directory: Path = LOCALES_DIR) -> tuple[CaptionLanguage, ...]:
    """All language files of the directory, in file-name order."""
    return tuple(CaptionLanguage.from_file(path) for path in sorted(directory.glob("*.json")))


LANGUAGES: tuple[CaptionLanguage, ...] = load_languages()

SERVINGS_FALLBACK_UNIT = "Portionen"
"""Unit of a servings count that a marker found without a unit, e.g. "Portionen: 2" or "serves 2"."""
