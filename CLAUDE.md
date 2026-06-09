# KI-Agent: YouTube Management Summary

## Zweck
Lokale Web-App (Streamlit), die YouTube-Videos automatisch als Management Summary aufbereitet. Der Nutzer gibt einen YouTube-Link ein — der Agent holt das Transkript und schickt es per Claude API zur Zusammenfassung.

## Stack
- **Python 3.9** (macOS, system Python)
- **Streamlit 1.50** — Web-UI, Start via `python3 -m streamlit run app.py`
- **youtube-transcript-api 1.2.4** — Transkript-Abruf (Instanz-API: `YouTubeTranscriptApi()`)
- **anthropic SDK** — Claude API, Modell: `claude-sonnet-4-6`
- **python-dotenv** — API-Key aus `.env`

## Projektstruktur
```
KI-Agent/
├── app.py            # Haupt-App (UI + Logik)
├── .env              # Anthropic API-Key (nicht committen)
├── .env.example      # Template
├── requirements.txt  # Abhängigkeiten
└── CLAUDE.md         # Diese Datei
```

## App starten
```bash
cd "/Users/marcosarfert/Documents/Büro/Claude/KI-Agent"
python3 -m streamlit run app.py
```
Läuft unter http://localhost:8501. `streamlit` ist nicht im PATH — immer `python3 -m streamlit` verwenden.

## Wichtige Eigenheiten
- **youtube-transcript-api v1.x** braucht eine Instanz: `api = YouTubeTranscriptApi()`, dann `api.list(video_id)` und `transcript.fetch()`. Einträge sind Objekte → `entry.text` (nicht `entry["text"]`).
- **Python 3.9**: keine `str | None` Syntax — stattdessen einfach ungetyptes Return oder `Optional[str]` aus `typing`.
- **Streamlit** fragt beim ersten Start nach E-Mail → mit `--browser.gatherUsageStats false` unterdrücken.

## Output-Format der Summary
Claude strukturiert die Antwort in vier Abschnitte:
1. Kernaussage (1 Satz)
2. Wichtigste Erkenntnisse (3–5 Bullets)
3. Details & Kontext (max. 200 Wörter)
4. Handlungsempfehlungen

## Behobene Fehler
| Fehler | Ursache | Fix |
|--------|---------|-----|
| `str \| None` SyntaxError | Python 3.9 unterstützt Union-Syntax erst ab 3.10 | Typ-Annotation entfernt |
| `list_transcripts` AttributeError | API-Breaking-Change in v1.x | `YouTubeTranscriptApi()` als Instanz + `api.list()` |
| `.env` doppelter Key | Nutzer trug `ANTHROPIC_API_KEY=ANTHROPIC_API_KEY=sk-...` ein | Duplikat entfernt |

## Nächste mögliche Erweiterungen
- Mehrere URLs auf einmal verarbeiten (Batch)
- Sprache der Summary wählbar machen
- Export als PDF oder Markdown-Datei
- Zusammenfassungen lokal speichern / History
