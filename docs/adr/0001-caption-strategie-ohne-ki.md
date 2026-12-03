# Instagram- und TikTok-Rezepte mit einer heuristischen Caption-Strategie im Mealie-Kern zerlegen

## Kontext

Ohne KI-Provider importiert Mealie Instagram- und TikTok-Beiträge nur über den OpenGraph-Fallback:
Die Caption landet in der Beschreibung, Zutaten und Schritte sind Platzhalter („Could not detect
ingredients / instructions“). Bisher hat ein externer Dienst (mealie-insta-parser) solche Rezepte
nach dem Import über die API umgebaut, angestoßen von einem Mealie-Benachrichtiger. Das kostet einen
zweiten Container, einen Benachrichtiger, eine Rezeptaktion, eine `HTTP_ALLOW_LIST`-Ausnahme und
einen Schleifenschutz gegen das eigene `recipe_updated`. Und es greift erst nach dem Speichern.

Upstream-Mealie importiert Videos nur mit KI (yt-dlp, Untertitel oder Transkript, dann ein
OpenAI-Provider).

## Entscheidung

- Eine neue Import-Strategie, die **Caption-Strategie** (`RecipeScraperSocialCaption`), zerlegt die
  Caption beim Import rein heuristisch, ohne KI und ohne Video- oder Audioverarbeitung. Die
  Heuristik ist die des mealie-insta-parser (`parse_caption()`), vollständig übernommen.
- **Reihenfolge:** nach den KI-Strategien, vor dem OpenGraph-Fallback, nur für Links von Instagram
  und TikTok. Wer KI eingerichtet hat, bekommt weiter den Video-Import mit Transkript. Findet die
  Strategie keine Zutaten, liefert sie nichts, und der Fallback arbeitet wie bisher. Als
  Primär-Strategie bekommt sie den FlareSolverr-Versuch bei Bot-Sperren.
- **Quelle der Caption ist die `og:description`**, ohne die Hülle, die Instagram darum legt
  (`1M likes, 1,969 comments - name on February 14, 2024: "…".`). Mealie lädt die Seite ohnehin;
  bei fünf geprüften Instagram-Beiträgen war sie vollständig. yt-dlp-Metadaten hätten denselben
  Text mit einer zweiten Anfrage an die Plattform geliefert, was eine Drosselung wahrscheinlicher
  macht. TikTok läuft vorerst genauso; yt-dlp wird nur nachgerüstet, falls sich die TikTok-
  `og:description` als gekürzt erweist.
- **Zutaten bleiben Freitext** (mit Abschnittstiteln), wie bei jedem anderen Import. Lebensmittel
  und Einheiten ordnet Mealies Zutaten-Parser zu. Der Resolver des externen Dienstes, das Anlegen
  fehlender Lebensmittel und die Übersetzung (MyMemory, LibreTranslate, EN→DE-Wörterbuch) werden
  nicht übernommen.
- **Sprachregeln gebündelt:** Schlüsselwörter für Überschriften, Portionen und Zeiten stehen in
  einer Tabelle pro Sprache, vorerst Deutsch und Englisch. Texte für Nutzer laufen über
  `en-US`-Übersetzungsschlüssel, damit ein späterer Upstream-PR möglich bleibt.
- **Bestehende Rezepte und der externe Dienst bleiben unberührt.** Beide vertragen sich: Der Dienst
  baut nur Rezepte mit Platzhaltern um, also nur die, bei denen die Caption-Strategie nichts gefunden
  hat.

## Konsequenzen

- Deutsche Zutatenzeilen werden schlechter strukturiert als vom Resolver des externen Dienstes,
  weil Mealies NLP-Parser vor allem englisch trainiert ist. Ein besserer deutscher Zutaten-Parser
  wäre ein eigenes Thema und keine Aufgabe dieser Strategie.
- Englische Rezepte bleiben englisch, außer die Gruppe nutzt die KI-Anreicherung.
- Eine Heuristik ohne KI weicht vom Upstream-Ansatz ab; ob die Maintainer sie annehmen, ist offen.
  Bis dahin lebt sie im Fork.
- Was der externe Dienst nur für das nachträgliche Umbauen brauchte, entfällt: die Markierung
  „(aus Caption)“, Neu-Parsen, Webhook, Warteschlange.
