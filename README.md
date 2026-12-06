# Spruchbild-Automatik (kostenlos)

Du pflegst nur `quotes.csv` (z. B. 1x im Monat). Alles andere läuft automatisch über GitHub Actions.

| Plattform | Ablauf |
|---|---|
| Facebook | vollautomatisch |
| Instagram | vollautomatisch |
| Pinterest | halbautomatisch: 1x im Monat die fertige Datei `pinterest_bulk.csv` hochladen (ca. 2 Min.) |

## Die Tabelle `quotes.csv`
Spalten: `text, author, background, platforms, date, status`
- **text**: der Spruch
- **author**: optional
- **background**: Dateiname aus dem Ordner `backgrounds/` (z. B. `nacht.jpg`)
- **platforms**: `fb`, `ig`, `pin` (mehrere mit Komma, z. B. `fb,ig,pin`)
- **date**: Veröffentlichungstag (`2026-12-01` oder `01.12.2026`)
- **status**: leer lassen, wird automatisch gefüllt

Bearbeiten geht direkt auf GitHub (Stift-Symbol) oder in Excel/Google Sheets (als CSV, UTF-8 speichern).

## Einrichtung (einmalig)

### 1. GitHub
1. Kostenloses Konto auf github.com, neues **öffentliches** Repository anlegen (nötig, damit Instagram die Bilder abrufen kann).
2. Alle Dateien dieses Ordners hochladen (Add file -> Upload files). Wichtig: auch den versteckten Ordner `.github`.
3. In `config.json` bei `github_repo` deinen Namen eintragen: `deinname/repo-name`. Außerdem Hashtags und Pinterest-Board anpassen.
4. Repo -> Settings -> Actions -> General -> Workflow permissions: **Read and write permissions**.

### 2. Hintergründe und Schrift
- Eigene Hintergrundbilder in `backgrounds/` legen (die 3 Beispiele kannst du löschen).
- Gewünschte Schrift (z. B. kostenlos von fonts.google.com) als `fonts/font.ttf` ablegen.
- Textfarbe (hell/dunkel) wird automatisch passend zum Hintergrund gewählt.

### 3. Facebook + Instagram freischalten (kostenlos, ohne App-Prüfung)
1. Instagram-Konto auf **Professionell** (Creator/Business) umstellen und mit deiner **Facebook-Seite** verknüpfen.
2. developers.facebook.com -> App erstellen (Typ "Business" bzw. "Andere"). Sie bleibt im Entwicklungsmodus. Das reicht, weil du selbst Admin bist.
3. Graph API Explorer (developers.facebook.com/tools/explorer): App wählen, **User Token** erzeugen mit den Rechten
   `pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic, instagram_content_publish, business_management`.
4. Langlebiges Token, im Browser aufrufen:
   `https://graph.facebook.com/v21.0/oauth/access_token?grant_type=fb_exchange_token&client_id=APP_ID&client_secret=APP_SECRET&fb_exchange_token=KURZES_TOKEN`
5. Seitentoken holen: `https://graph.facebook.com/v21.0/me/accounts?access_token=LANGLEBIGES_TOKEN`
   -> `id` = **FB_PAGE_ID**, `access_token` = **FB_PAGE_TOKEN** (läuft nicht ab).
6. Instagram-ID: `https://graph.facebook.com/v21.0/PAGE_ID?fields=instagram_business_account&access_token=PAGE_TOKEN`
   -> `instagram_business_account.id` = **IG_USER_ID**.
7. GitHub: Repo -> Settings -> Secrets and variables -> Actions -> New repository secret. Drei Secrets anlegen: `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `IG_USER_ID`.

### 4. Test
Repo -> Actions -> "Spruchbilder" -> Run workflow. Danach liegen die Bilder in `images/`, und Einträge mit heutigem oder früherem Datum werden gepostet.

## Dein Monatsablauf
1. 30-60 neue Zeilen in `quotes.csv` eintragen und speichern. Die Bilder entstehen automatisch.
2. Nach ca. 1 Minute `pinterest_bulk.csv` aus dem Repo herunterladen und bei Pinterest hochladen (Business-Konto -> Erstellen -> Pins in Masse erstellen). Falls Pinterests Spaltenvorlage abweicht, Spaltennamen anpassen.
3. Fertig. Facebook und Instagram laufen jeden Tag von allein.

## Gut zu wissen
- Fehler (z. B. abgelaufenes Token) meldet GitHub per E-Mail ("Workflow failed").
- Ältere Einträge (> `max_nachholen_tage`) werden nicht nachgeholt, damit nie ein Stapel auf einmal erscheint.
- Pinterest-Bulk deckt maximal die nächsten 30 Tage ab, daher monatlich hochladen.
- Uhrzeit ändern: `cron` in `.github/workflows/spruchbilder.yml` (Zeit in UTC).
