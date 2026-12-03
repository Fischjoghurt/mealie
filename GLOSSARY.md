# Glossar

Begriffe dieses Forks, wie sie in Code, Issues und Tests verwendet werden.

## Import aus sozialen Medien

**Caption**: der Text, den die Person unter einen Instagram- oder TikTok-Beitrag geschrieben hat. Er enthält meist das ganze Rezept als Fließtext: Zutaten, Schritte, Tipps, dazu Hashtags, Emojis und Werbezeilen. Wo sie steht, hängt von der Plattform ab: Bei Instagram steht sie in der `og:description` der Beitragsseite, eingepackt in Likes, Kommentare, Konto und Datum; die Caption ist nur der Text in den Anführungszeichen. TikTok liefert Mealie Seiten ohne OpenGraph-Tags; dort steht sie in den Videodaten der Seite (`__UNIVERSAL_DATA_FOR_REHYDRATION__`), eine Zeile pro Eintrag in `contents`, ersatzweise einzeilig in `desc`. Nicht die Beschreibung des Rezepts in Mealie; die Caption ist die Quelle, aus der Beschreibung, Zutaten und Schritte erst entstehen.
_Vermeiden_: Beschreibung, Post-Text, Bildunterschrift

**Caption-Strategie** (`RecipeScraperSocialCaption`): die Import-Strategie, die aus der Caption eines Instagram- oder TikTok-Beitrags ohne KI ein Rezept zerlegt. Sie läuft nur, wenn die Gruppe keine KI eingeschaltet hat; sonst behalten der KI-Seitenimport und der KI-Videoimport den Vorrang. Sie ersetzt also nur das Platzhalter-Gerüst des OpenGraph-Fallbacks; findet sie keine Zutaten, liefert sie nichts und der Fallback übernimmt. Sie zerlegt nur beim Import, bereits gespeicherte Rezepte fasst sie nicht an.
_Vermeiden_: Insta-Parser, Rezept-Umbau (das ist der externe Dienst, der gespeicherte Rezepte nachträglich umbaut)

**Original-Caption-Notiz**: die Notiz eines importierten Rezepts, die die ungekürzte Caption enthält. Sie ist die einzige Stelle, an der der Text vollständig erhalten bleibt, wenn die Caption-Strategie etwas falsch zuordnet.
