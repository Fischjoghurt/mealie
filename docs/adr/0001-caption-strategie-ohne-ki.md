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
- **Reihenfolge:** nur für Links von Instagram und TikTok, und nur, wenn die Gruppe keine KI
  eingeschaltet hat. Mit KI behalten der KI-Seitenimport und der KI-Videoimport (Transkript) den
  Vorrang; die Caption-Strategie tritt dann zurück, auch wenn die KI nichts liefert. Sie ersetzt also
  nur das Platzhalter-Gerüst des OpenGraph-Fallbacks. Findet sie keine Zutaten, liefert sie nichts,
  und der Fallback arbeitet wie bisher. Als Primär-Strategie bekommt sie den FlareSolverr-Versuch
  bei Bot-Sperren.
- **Quelle der Caption je Plattform:**
  - Instagram: die `og:description`, ohne die Hülle, die Instagram darum legt
    (`1M likes, 1,969 comments - name on February 14, 2024: "…".`). Mealie lädt die Seite ohnehin;
    bei fünf geprüften Instagram-Beiträgen war sie vollständig.
  - TikTok: Seiten, die Mealie serverseitig lädt, haben keine OpenGraph-Tags. Die Caption steht in
    den Videodaten der Seite (`__UNIVERSAL_DATA_FOR_REHYDRATION__`): `contents` enthält eine Zeile
    pro Eintrag, ersatzweise gilt das einzeilige `desc`. Das Titelbild kommt aus `video.cover`. Bei
    drei geprüften Seiten war `desc` ungekürzt (1749, 775 und 714 Zeichen, gleich `shareMeta.desc`).
  - yt-dlp-Metadaten hätten denselben Text mit einer zweiten Anfrage an die Plattform geliefert, was
    eine Drosselung wahrscheinlicher macht. Da keine Kürzung auftrat, braucht es yt-dlp nicht.
- **OpenGraph-Fallback für TikTok:** Fehlen die OpenGraph-Tags, baut der Fallback das
  Platzhalter-Gerüst aus den TikTok-Videodaten: Name aus der Caption, die Caption als Beschreibung,
  das Titelbild als Bild.
- **Name:** die erste aussagekräftige Zeile der Caption. Gibt es keine, gilt die erste Zeile, die
  weder Überschrift noch Werbung ist, nie der Seitentitel (bei Instagram
  „<Konto> on Instagram: …“).
- **Zutaten bleiben Freitext** (mit Abschnittstiteln), wie bei jedem anderen Import. Lebensmittel
  und Einheiten ordnet Mealies Zutaten-Parser zu. Der Resolver des externen Dienstes, das Anlegen
  fehlender Lebensmittel und die Übersetzung (MyMemory, LibreTranslate, EN→DE-Wörterbuch) werden
  nicht übernommen.
- **Sprachregeln gebündelt:** Die Wörter, die der Parser sucht (Überschriften, Portionen, Zeiten,
  Einheiten, Verben, Werbezeilen), stehen in einer JSON-Datei pro Sprache in
  `mealie/services/scraper/social_caption/locales/`, vorerst Deutsch und Englisch. Eine neue Sprache
  braucht nur eine neue Datei. Die Dateien sind Daten für den Parser, keine Texte für Nutzer: Crowdin
  verwaltet sie nicht, und die Regel „nur `en-US` anfassen“ gilt für sie nicht. In die
  Message-Dateien von Mealie gehören sie nicht, weil sie diese überladen würden und die Wortlisten
  sich nicht Wort für Wort übersetzen lassen. Texte für Nutzer laufen über
  `en-US`-Übersetzungsschlüssel, damit ein späterer Upstream-PR möglich bleibt.
- **Bestehende Rezepte und der externe Dienst bleiben unberührt.** Beide vertragen sich: Der Dienst
  baut nur Rezepte mit Platzhaltern um, also nur die, bei denen die Caption-Strategie nichts gefunden
  hat.

## Konsequenzen

- Deutsche Zutatenzeilen werden schlechter strukturiert als vom Resolver des externen Dienstes,
  weil Mealies NLP-Parser vor allem englisch trainiert ist. Ein besserer deutscher Zutaten-Parser
  wäre ein eigenes Thema und keine Aufgabe dieser Strategie.
- Englische Rezepte bleiben englisch. Die KI-Anreicherung von Caption-Rezepten (User Story 25)
  entfällt: Hat die Gruppe KI eingeschaltet, läuft die Caption-Strategie gar nicht.
- Eine Heuristik ohne KI weicht vom Upstream-Ansatz ab; ob die Maintainer sie annehmen, ist offen.
  Bis dahin lebt sie im Fork.
- Was der externe Dienst nur für das nachträgliche Umbauen brauchte, entfällt: die Markierung
  „(aus Caption)“, Neu-Parsen, Webhook, Warteschlange.
