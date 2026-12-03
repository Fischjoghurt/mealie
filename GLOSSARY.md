# Glossar

Begriffe dieses Forks, wie sie in Code, Issues und Tests verwendet werden.

## Import aus sozialen Medien

**Caption**: der Text, den die Person unter einen Instagram- oder TikTok-Beitrag geschrieben hat. Er enthält meist das ganze Rezept als Fließtext: Zutaten, Schritte, Tipps, dazu Hashtags, Emojis und Werbezeilen. Beim Import steht sie in der `og:description` der Beitragsseite, eingepackt in Likes, Kommentare und Datum; die Caption ist nur der Text in den Anführungszeichen. Nicht die Beschreibung des Rezepts in Mealie; die Caption ist die Quelle, aus der Beschreibung, Zutaten und Schritte erst entstehen.
_Vermeiden_: Beschreibung, Post-Text, Bildunterschrift

**Caption-Strategie** (`RecipeScraperSocialCaption`): die Import-Strategie, die aus der Caption eines Instagram- oder TikTok-Beitrags ohne KI ein Rezept zerlegt. Sie läuft nach den KI-Strategien und vor dem OpenGraph-Fallback; findet sie keine Zutaten, liefert sie nichts und der Fallback übernimmt. Sie zerlegt nur beim Import, bereits gespeicherte Rezepte fasst sie nicht an.
_Vermeiden_: Insta-Parser, Rezept-Umbau (das ist der externe Dienst, der gespeicherte Rezepte nachträglich umbaut)

**Original-Caption-Notiz**: die Notiz eines importierten Rezepts, die die ungekürzte Caption enthält. Sie ist die einzige Stelle, an der der Text vollständig erhalten bleibt, wenn die Caption-Strategie etwas falsch zuordnet.
