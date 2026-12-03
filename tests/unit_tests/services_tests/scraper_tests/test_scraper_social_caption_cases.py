"""The caption cases of mealie-insta-parser (`tests/test_caption.py`), run through `RecipeScraper.scrape()`.

Each test carries the name of the case it ports, so the two collections stay comparable. The captions come from that
test file; none is a real post. Only the finished recipe is checked: ingredient text is the ingredient's note, parsed
notes come before the Original Caption note, servings arrive via the recipe yield.
"""

import pytest

from tests.utils.social_caption import (
    PLACEHOLDER_INGREDIENTS,
    PLACEHOLDER_STEPS,
    import_caption,
    ingredients,
    instagram_page,
    notes,
    scrape_page,
    steps,
    titled_ingredients,
)

ORIGINAL_CAPTION = "Original Caption"


# --- TestHeaders ---


@pytest.mark.asyncio
async def test_german_with_headers_and_emojis(monkeypatch: pytest.MonkeyPatch):
    caption = """Die cremigste One-Pot-Pasta 🍝 in nur 15 Minuten!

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
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == [
        "250 g Spaghetti",
        "1 Zwiebel",
        "2 Knoblauchzehen",
        "200 ml Sahne",
        "1 Prise Salz",
        "Parmesan",
    ]
    assert len(steps(recipe)) == 3
    assert steps(recipe)[0] == "Zwiebel und Knoblauch fein hacken."
    assert steps(recipe)[2].startswith("10 Min. köcheln")
    assert recipe.recipe_servings == 2
    assert recipe.description is not None
    assert "One-Pot-Pasta" in recipe.description
    assert "#" not in recipe.description
    assert "Folgt mir" not in recipe.description
    assert notes(recipe)[:-1] == [("Tipp", "Mit frischem Basilikum servieren.")]
    assert notes(recipe)[-1] == (ORIGINAL_CAPTION, caption)


@pytest.mark.asyncio
async def test_english_with_sections(monkeypatch: pytest.MonkeyPatch):
    caption = """Crispy chickpea bowl 🥗

Ingredients:
For the bowl:
- 1 can chickpeas
- 1 tbsp olive oil
- 1 cup rice
For the dressing:
- 2 tbsp tahini
- juice of 1 lemon

Instructions:
Preheat the oven to 200C.
Toss chickpeas with oil and roast for 25 minutes.
Whisk the dressing and serve over rice.

Save this for later! #healthy"""
    recipe = await import_caption(monkeypatch, caption)

    assert titled_ingredients(recipe) == [
        ("1 can chickpeas", "For the bowl"),
        ("1 tbsp olive oil", None),
        ("1 cup rice", None),
        ("2 tbsp tahini", "For the dressing"),
        ("juice of 1 lemon", None),
    ]
    assert len(steps(recipe)) == 3
    assert recipe.description == "Crispy chickpea bowl"


@pytest.mark.asyncio
async def test_inline_header_comma_list(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Schnelle Pancakes!\nZutaten: 200 g Mehl, 2 Eier, 300 ml Milch, 1 EL Zucker\n"
        "Zubereitung: Alles verrühren. Pfanne erhitzen. Portionsweise ausbacken."
    )
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == ["200 g Mehl", "2 Eier", "300 ml Milch", "1 EL Zucker"]
    assert steps(recipe) == ["Alles verrühren.", "Pfanne erhitzen.", "Portionsweise ausbacken."]


@pytest.mark.asyncio
async def test_collapsed_single_line(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Bester Hummus Zutaten: 1 Dose Kichererbsen • 2 EL Tahin • 1 Zitrone • 1 Knoblauchzehe "
        "Zubereitung: Alles in den Mixer geben und cremig pürieren."
    )
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == ["1 Dose Kichererbsen", "2 EL Tahin", "1 Zitrone", "1 Knoblauchzehe"]
    assert steps(recipe) == ["Alles in den Mixer geben und cremig pürieren."]
    assert recipe.description == "Bester Hummus"


# --- TestRealWorld ---


@pytest.mark.asyncio
async def test_usage_note_without_amount(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Zutaten\n200 g Mehl\nÖl, zum Braten\nSalz, nach Geschmack\n\nZubereitung\nMehl mit Öl verrühren und braten."
    )
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == ["200 g Mehl", "Öl, zum Braten", "Salz, nach Geschmack"]
    assert len(steps(recipe)) == 1


@pytest.mark.asyncio
async def test_unicode_line_separators(monkeypatch: pytest.MonkeyPatch):
    # Instagram sometimes joins list lines with U+2028 instead of "\n".
    caption = (
        "Garlic Tofu Sandwich\n\nIngredients\n\n"
        "For the Tofu: 1 block tofu, pressed 1 cup all-purpose flour Salt, to taste\n"
        "For the Sandwich: Burger buns Pickles\n\n"
        "Instructions\n\nPress the tofu and cut it into pieces.\n\n"
        "Save the cut-off tofu pieces for other recipes.\n\n"
        "Fry the tofu until golden.\n\nSave this for later!"
    )
    recipe = await import_caption(monkeypatch, caption)

    assert titled_ingredients(recipe) == [
        ("1 block tofu, pressed", "For the Tofu"),
        ("1 cup all-purpose flour", None),
        ("Salt, to taste", None),
        ("Burger buns", "For the Sandwich"),
        ("Pickles", None),
    ]
    assert steps(recipe) == [
        "Press the tofu and cut it into pieces.",
        "Save the cut-off tofu pieces for other recipes.",
        "Fry the tofu until golden.",
    ]


@pytest.mark.asyncio
async def test_comma_descriptors_and_nutrition(monkeypatch: pytest.MonkeyPatch):
    caption = """Rezept 60/100 - Knusprige Bowl 🥔🌱

Zutaten für 3 Portionen

Für die knusprigen Kartoffeln
* 1 kg kleine Kartoffeln (Drillinge)
* 1 TL Paprikapulver, edelsüß
* Pfeffer

Für das Kichererbsen-Topping
* 2 Dosen Kichererbsen (insg. 480 g Abtropfgewicht)
* 1 rote Paprika, klein gewürfelt
* Salz und Pfeffer

Zubereitung
1. Kartoffeln waschen und im Airfryer bei 190 °C etwa 30 Minuten backen.
2. Alles auf drei Bowls verteilen. Guten Appetit! 🌱

Nährwerte bei 3 Portionen:
Kalorien: 677 kcal
Protein: 30 g"""
    recipe = await import_caption(monkeypatch, caption)

    assert titled_ingredients(recipe) == [
        ("1 kg kleine Kartoffeln (Drillinge)", "Für die knusprigen Kartoffeln"),
        ("1 TL Paprikapulver, edelsüß", None),
        ("Pfeffer", None),
        ("2 Dosen Kichererbsen (insg. 480 g Abtropfgewicht)", "Für das Kichererbsen-Topping"),
        ("1 rote Paprika, klein gewürfelt", None),
        ("Salz und Pfeffer", None),
    ]
    assert len(steps(recipe)) == 2
    assert notes(recipe)[:-1] == [("Nährwerte bei 3 Portionen", "Kalorien: 677 kcal\nProtein: 30 g")]
    assert recipe.recipe_servings == 3
    # the counter prefix "Rezept 60/100 -" does not reach the name
    assert recipe.name == "Knusprige Bowl"


@pytest.mark.asyncio
async def test_sections_collapsed_into_one_line_each(monkeypatch: pytest.MonkeyPatch):
    # The line breaks inside each section are gone.
    caption = """EP2: Veganes Chicken Alfredo mit krossen Austernpilzen 🍄

🍽️ Portionen: 2 | 🔥 Schwierigkeit: einfach

Für die Austernpilze
350–400 g Austernpilze in 2 großen, möglichst flachen Clustern 1 EL neutrales Öl ½ TL geräuchertes Paprikapulver ¼ TL Knoblauchpulver Salz und schwarzer Pfeffer

Für die Pasta und Soße
250 g Bandnudeln ohne Ei 1 EL vegane Butter 3 Knoblauchzehen 250 ml ungesüßte Hafersahne Ca. 300 ml Nudelwasser, nach Bedarf 1–3 EL Cashewparmesan 1–2 TL Zitronensaft Salz und schwarzer Pfeffer

Für den Cashewparmesan
40 g Cashewkerne 2 EL Hefeflocken ¼ TL Knoblauchpulver ¼ TL Salz

Zum Servieren
Etwas Cashewparmesan 1–2 EL frische Petersilie Frisch gemahlener schwarzer Pfeffer

👨🏽‍🍳 ZUBEREITUNG
1. Cashewkerne, Hefeflocken, Knoblauchpulver und Salz fein und krümelig mixen.
2. Öl in einer großen Pfanne erhitzen. Pilzcluster hineingeben und 4–6 Minuten braten."""  # noqa: E501
    recipe = await import_caption(monkeypatch, caption)

    assert titled_ingredients(recipe) == [
        ("350–400 g Austernpilze in 2 großen, möglichst flachen Clustern", "Für die Austernpilze"),
        ("1 EL neutrales Öl", None),
        ("½ TL geräuchertes Paprikapulver", None),
        ("¼ TL Knoblauchpulver", None),
        ("Salz und schwarzer Pfeffer", None),
        ("250 g Bandnudeln ohne Ei", "Für die Pasta und Soße"),
        ("1 EL vegane Butter", None),
        ("3 Knoblauchzehen", None),
        ("250 ml ungesüßte Hafersahne", None),
        ("Ca. 300 ml Nudelwasser, nach Bedarf", None),
        ("1–3 EL Cashewparmesan", None),
        ("1–2 TL Zitronensaft", None),
        ("Salz und schwarzer Pfeffer", None),
        ("40 g Cashewkerne", "Für den Cashewparmesan"),
        ("2 EL Hefeflocken", None),
        ("¼ TL Knoblauchpulver", None),
        ("¼ TL Salz", None),
        ("Etwas Cashewparmesan", "Zum Servieren"),
        ("1–2 EL frische Petersilie", None),
        ("Frisch gemahlener schwarzer Pfeffer", None),
    ]
    assert [step[:12] for step in steps(recipe)] == ["Cashewkerne,", "Öl in einer "]
    assert "Für die Austernpilze" not in (recipe.description or "")


# --- TestNoHeaders ---


@pytest.mark.asyncio
async def test_ingredients_detected_without_header(monkeypatch: pytest.MonkeyPatch):
    caption = """Mein Lieblings-Frühstück ☀️

200 g Haferflocken
400 ml Milch
1 Banane
1 TL Zimt

Haferflocken mit Milch aufkochen und 5 Minuten quellen lassen.
Banane in Scheiben schneiden und mit Zimt darüber streuen.

Speichert euch das Rezept! #breakfast"""
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == ["200 g Haferflocken", "400 ml Milch", "1 Banane", "1 TL Zimt"]
    assert len(steps(recipe)) == 2
    assert recipe.description == "Mein Lieblings-Frühstück"


@pytest.mark.asyncio
async def test_intro_with_number_not_ingredient(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "5 Minuten Snack, der immer geht!\n\nZutaten:\n2 Eier\n1 Avocado\n\n"
        "Eier kochen, Avocado zerdrücken und alles anrichten."
    )
    recipe = await import_caption(monkeypatch, caption)

    assert ingredients(recipe) == ["2 Eier", "1 Avocado"]
    assert "5 Minuten Snack" in (recipe.description or "")


@pytest.mark.asyncio
async def test_no_recipe(monkeypatch: pytest.MonkeyPatch):
    recipe = await import_caption(monkeypatch, "Was für ein schöner Tag am See! 🌊 #sommer")

    # no ingredients: the caption strategy steps aside and the OpenGraph fallback builds its skeleton
    assert ingredients(recipe) == PLACEHOLDER_INGREDIENTS
    assert steps(recipe) == PLACEHOLDER_STEPS


@pytest.mark.asyncio
async def test_numbered_steps_without_header(monkeypatch: pytest.MonkeyPatch):
    caption = """Zutaten:
500 g Hackfleisch
1 Ei
1 Zwiebel
1. Zwiebel würfeln.
2. Alles vermengen und Bällchen formen.
3. In der Pfanne 10 Minuten braten."""
    recipe = await import_caption(monkeypatch, caption)

    assert len(ingredients(recipe)) == 3
    assert steps(recipe) == [
        "Zwiebel würfeln.",
        "Alles vermengen und Bällchen formen.",
        "In der Pfanne 10 Minuten braten.",
    ]


# --- TestMeta ---


@pytest.mark.asyncio
async def test_times_and_servings(monkeypatch: pytest.MonkeyPatch):
    caption = "Zubereitungszeit: 15 Min\nBackzeit: 25 Minuten\nfür 4 Portionen\nZutaten:\n1 kg Kartoffeln\n2 EL Öl"
    recipe = await import_caption(monkeypatch, caption)

    assert recipe.prep_time == "15 Min"
    assert recipe.perform_time == "25 Minuten"
    assert recipe.recipe_servings == 4


# --- TestOgExtraction ---


@pytest.mark.asyncio
async def test_strip_english_prefix(monkeypatch: pytest.MonkeyPatch):
    caption = "Pasta night!\nZutaten:\n200 g Nudeln"
    recipe = await import_caption(monkeypatch, caption)

    assert notes(recipe)[-1] == (ORIGINAL_CAPTION, caption)
    assert ingredients(recipe) == ["200 g Nudeln"]


@pytest.mark.asyncio
async def test_strip_german_prefix(monkeypatch: pytest.MonkeyPatch):
    caption = "Leckere Suppe\nZutaten: 1 Kürbis"
    recipe = await import_caption(monkeypatch, caption, german_envelope=True)

    assert notes(recipe)[-1] == (ORIGINAL_CAPTION, caption)
    assert ingredients(recipe) == ["1 Kürbis"]


@pytest.mark.asyncio
async def test_plain_caption_untouched(monkeypatch: pytest.MonkeyPatch):
    # "Einfach lecker" alone has no ingredients and would only give the skeleton, so a line is added.
    caption = "Einfach lecker\nZutaten:\n200 g Nudeln"
    recipe = await scrape_page(monkeypatch, instagram_page("chef.max", caption, description=caption))

    assert notes(recipe)[-1] == (ORIGINAL_CAPTION, caption)
    assert ingredients(recipe) == ["200 g Nudeln"]


@pytest.mark.asyncio
async def test_from_title_when_description_empty(monkeypatch: pytest.MonkeyPatch):
    caption = "Pizza Zutaten: 1 Teig"
    recipe = await scrape_page(monkeypatch, instagram_page("Chef Max", caption, description=""))

    assert notes(recipe)[-1] == (ORIGINAL_CAPTION, caption)
    assert ingredients(recipe) == ["1 Teig"]


@pytest.mark.asyncio
async def test_better_name(monkeypatch: pytest.MonkeyPatch):
    recipe = await import_caption(monkeypatch, "Die beste Lasagne 🍝 ever!\nZutaten:\n1 Packung Platten")

    assert recipe.name == "Die beste Lasagne ever"


# --- Beyond test_caption.py: step numbering and spacer lines the issue lists ---


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first, second",
    [("1)", "2)"), ("Schritt 1:", "Schritt 2:"), ("Step 1:", "Step 2:")],
)
async def test_step_numbering_styles(monkeypatch: pytest.MonkeyPatch, first: str, second: str):
    caption = (
        "Rührei\n\nZutaten:\n3 Eier\n1 EL Butter\n\nZubereitung:\n"
        f"{first} Eier verquirlen.\n{second} In Butter langsam stocken lassen."
    )
    recipe = await import_caption(monkeypatch, caption)

    assert steps(recipe) == ["Eier verquirlen.", "In Butter langsam stocken lassen."]


@pytest.mark.asyncio
async def test_spacer_lines_and_hashtags_leave_no_trace(monkeypatch: pytest.MonkeyPatch):
    caption = (
        "Rührei 🍳\n.\n⠀\nZutaten:\n3 Eier\n.\n1 EL Butter\n⠀\n"
        "Zubereitung:\nAlles in der Pfanne stocken lassen.\n.\n#eggs #breakfast"
    )
    recipe = await import_caption(monkeypatch, caption)

    assert recipe.description == "Rührei"
    assert ingredients(recipe) == ["3 Eier", "1 EL Butter"]
    assert steps(recipe) == ["Alles in der Pfanne stocken lassen."]
    assert notes(recipe)[:-1] == []
