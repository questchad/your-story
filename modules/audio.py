"""Speech, both directions, using ElevenLabs:
- Speech to text (STT): transcribe the student's recorded answer
- Text to speech (TTS): turn the interviewer's reply into spoken audio
"""
import base64
import os
from time import perf_counter
import uuid

from elevenlabs.client import ElevenLabs
from loguru import logger
import streamlit as st


@st.cache_resource()
def load_elevenlabs_client():
    """Create the ElevenLabs connection once and share it across reruns (that's what cache_resource does)."""
    return ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY_DEV"))


def transcribe(elevenlabs_client, recording, config):
    """Turn the student's recording (from st.audio_input) into text."""
    start = perf_counter()
    response = elevenlabs_client.speech_to_text.convert(file=recording, model_id=config["STT_MODEL"])
    logger.info(f"STT: {perf_counter() - start:.1f} seconds. Student said: {response.text}")
    return response.text


def text_to_speech(elevenlabs_client, text, config):
    """Turn the interviewer's text into MP3 audio, returned as bytes."""
    start = perf_counter()
    audio_chunks = elevenlabs_client.text_to_speech.convert(
        text=text,
        voice_id=config["VOICE_ID"],
        model_id=config["TTS_MODEL"],
    )
    audio_bytes = b"".join(audio_chunks)  # ElevenLabs sends the audio in pieces; join them into one file
    logger.info(f"TTS: {perf_counter() - start:.1f} seconds")
    return audio_bytes


def play_audio(audio_bytes):
    """Play audio in the student's browser, with no visible player.

    This works both locally and on Streamlit Community Cloud, because the audio is embedded in the page
    itself and the browser plays it (the server may be far away from the student).

    The audio keeps playing after this Streamlit run ends. It stops only if the page is redrawn
    without it, which happens on the next rerun (for example, when the student submits a recording).
    So callers must not call st.rerun() right after this, or the audio gets cut off.
    """
    audio_base64 = base64.b64encode(audio_bytes).decode("utf-8")
    # A unique id helps avoid audio glitches from the browser treating this as an old player
    player_id = uuid.uuid4().hex
    # The audio goes in the <audio> tag's own src, not in a <source> tag inside it.
    # When two players appear in a row in the same spot on the page (for example, after "Skip to next photo"),
    # the page may reuse the old player and just swap in the new audio. Browsers load and autoplay a new
    # <audio src>, but they ignore a changed <source src>, which would leave the interviewer silent.
    st.markdown(
        f"""
        <audio id="audio_{player_id}" autoplay style="display:none" src="data:audio/mp3;base64,{audio_base64}"></audio>
        """,
        unsafe_allow_html=True,
    )
