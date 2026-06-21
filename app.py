import os
import re
import streamlit as st
from dotenv import load_dotenv
import requests
try:
    from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled
    from youtube_transcript_api.proxies import GenericProxyConfig
    _YT_API_AVAILABLE = True
except ImportError:
    _YT_API_AVAILABLE = False
import anthropic

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
SUPADATA_API_KEY = os.getenv("SUPADATA_API_KEY")

SUMMARY_PROMPT = """Du bist ein erfahrener Business-Analyst und Kommunikationsexperte.
Erstelle aus dem folgenden YouTube-Video-Transkript eine ausführliche Management Summary auf Deutsch.

Struktur der Summary:

## Kernaussage
2–3 Sätze, die das zentrale Thema, den Kontext und die Relevanz des Videos beschreiben.

## Wichtigste Erkenntnisse
5–8 ausführliche Bullet Points. Jeder Punkt enthält nicht nur die Aussage, sondern auch die Begründung oder den Beleg aus dem Video.

## Inhaltliche Vertiefung
Ausführliche Zusammenfassung (400–600 Wörter) der wichtigsten Argumente, Daten, Beispiele und Zusammenhänge. Gehe auf die Logik und den roten Faden des Videos ein.

## Zahlen & Fakten
Alle konkreten Zahlen, Statistiken, Namen, Daten oder Quellen, die im Video genannt werden — als übersichtliche Liste.

## Kritische Einordnung
Kurze Einschätzung: Was ist stark an den Argumenten? Was fehlt oder könnte hinterfragt werden?

## Handlungsempfehlungen
3–5 konkrete Maßnahmen oder Schlussfolgerungen, die sich aus dem Video ableiten lassen — mit kurzer Begründung jeweils.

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


def _fetch_via_supadata(video_id: str) -> str:
    resp = requests.get(
        "https://api.supadata.ai/v1/youtube/transcript",
        params={"videoId": video_id, "text": "true"},
        headers={"x-api-key": SUPADATA_API_KEY},
        timeout=30,
    )
    if resp.status_code == 404:
        raise ValueError("Kein Transkript für dieses Video verfügbar.")
    if resp.status_code == 401:
        raise ValueError("Ungültiger Supadata API-Key.")
    resp.raise_for_status()
    data = resp.json()
    content = data.get("content", "")
    if not content:
        raise ValueError("Supadata hat kein Transkript zurückgegeben.")
    return content if isinstance(content, str) else " ".join(s["text"] for s in content)


def _fetch_via_yt_api(video_id: str) -> str:
    proxy_url = os.getenv("PROXY_URL")
    if proxy_url:
        proxy_config = GenericProxyConfig(http_url=proxy_url, https_url=proxy_url)
        api = YouTubeTranscriptApi(proxy_config=proxy_config)
    else:
        api = YouTubeTranscriptApi()
    transcript_list = api.list(video_id)
    try:
        transcript = transcript_list.find_manually_created_transcript(["de", "en"])
    except Exception:
        try:
            transcript = transcript_list.find_generated_transcript(["de", "en"])
        except Exception:
            transcript = next(iter(transcript_list))
    fetched = transcript.fetch()
    return " ".join(entry.text for entry in fetched)


def fetch_transcript(video_id: str) -> str:
    if SUPADATA_API_KEY:
        return _fetch_via_supadata(video_id)
    if _YT_API_AVAILABLE:
        return _fetch_via_yt_api(video_id)
    raise RuntimeError("Kein Transkript-Dienst konfiguriert. Setze SUPADATA_API_KEY in der .env Datei.")


def summarize_with_claude(transcript: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = SUMMARY_PROMPT.format(transcript=transcript[:100_000])

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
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
                err_msg = str(e)
                if "blocking" in err_msg.lower() or "ip" in err_msg.lower() or "cloud" in err_msg.lower():
                    st.error(
                        "YouTube blockiert Anfragen aus dieser Cloud-Umgebung.\n\n"
                        "**Lösung:** Trage einen `SUPADATA_API_KEY` in deine `.env` Datei ein "
                        "(kostenlos unter [supadata.ai](https://supadata.ai))."
                    )
                else:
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
