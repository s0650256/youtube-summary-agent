import os
import re
import streamlit as st
from dotenv import load_dotenv
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled
import anthropic

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

SUMMARY_PROMPT = """Du bist ein erfahrener Business-Analyst.
Erstelle aus dem folgenden YouTube-Video-Transkript eine prägnante Management Summary auf Deutsch.

Struktur der Summary:
## Kernaussage
Ein Satz, der das zentrale Thema des Videos beschreibt.

## Wichtigste Erkenntnisse
3–5 Bullet Points mit den zentralen Inhalten.

## Details & Kontext
Kompakte Zusammenfassung der wichtigsten Argumente, Daten und Beispiele (max. 200 Wörter).

## Handlungsempfehlungen
Was lässt sich aus diesem Video ableiten oder umsetzen?

---
Transkript:
{transcript}
"""


def extract_video_id(url: str):
    patterns = [
        r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def fetch_transcript(video_id: str) -> str:
    api = YouTubeTranscriptApi()
    transcript_list = api.list(video_id)

    # Bevorzuge manuelle Transkripte, dann automatische
    try:
        transcript = transcript_list.find_manually_created_transcript(["de", "en"])
    except Exception:
        try:
            transcript = transcript_list.find_generated_transcript(["de", "en"])
        except Exception:
            transcript = next(iter(transcript_list))

    fetched = transcript.fetch()
    return " ".join(entry.text for entry in fetched)


def summarize_with_claude(transcript: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = SUMMARY_PROMPT.format(transcript=transcript[:100_000])

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


# ── UI ──────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="YouTube → Management Summary",
    page_icon="📋",
    layout="centered",
)

st.title("📋 YouTube Management Summary")
st.caption("Füge einen YouTube-Link ein — der KI-Agent holt das Transkript und erstellt eine Management Summary.")

if not ANTHROPIC_API_KEY:
    st.error("Kein Anthropic API-Key gefunden. Erstelle eine `.env` Datei mit `ANTHROPIC_API_KEY=sk-ant-...`")
    st.stop()

url = st.text_input(
    "YouTube-URL",
    placeholder="https://www.youtube.com/watch?v=...",
    label_visibility="collapsed",
)

run = st.button("Summary erstellen", type="primary", disabled=not url)

if run and url:
    video_id = extract_video_id(url)

    if not video_id:
        st.error("Ungültige YouTube-URL. Bitte überprüfe den Link.")
    else:
        with st.status("Wird verarbeitet...", expanded=True) as status:
            st.write("📥 Transkript wird geladen...")
            try:
                transcript = fetch_transcript(video_id)
                word_count = len(transcript.split())
                st.write(f"✅ Transkript geladen ({word_count:,} Wörter)")
            except TranscriptsDisabled:
                st.error("Dieses Video hat keine Transkripte aktiviert.")
                st.stop()
            except NoTranscriptFound:
                st.error("Kein Transkript für dieses Video verfügbar.")
                st.stop()
            except Exception as e:
                st.error(f"Fehler beim Laden des Transkripts: {e}")
                st.stop()

            st.write("🤖 Claude erstellt die Management Summary...")
            try:
                summary = summarize_with_claude(transcript)
                status.update(label="Fertig!", state="complete")
            except anthropic.AuthenticationError:
                st.error("Ungültiger API-Key. Überprüfe deine `.env` Datei.")
                st.stop()
            except Exception as e:
                st.error(f"Fehler bei der KI-Analyse: {e}")
                st.stop()

        st.divider()
        st.markdown(summary)

        st.download_button(
            label="Summary als .txt herunterladen",
            data=summary,
            file_name=f"summary_{video_id}.txt",
            mime="text/plain",
        )

        with st.expander("Vollständiges Transkript anzeigen"):
            st.text_area("Transkript", transcript, height=300, label_visibility="collapsed")
