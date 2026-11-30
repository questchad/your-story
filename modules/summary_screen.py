"""The summary screen: a montage of the photos with one word each, an overall summary, a spoken goodbye,
and a button to download all of it as an image."""
import streamlit as st

from modules.audio import play_audio, text_to_speech
from modules.image import make_summary_image
from modules.llm import ask_interviewer, summarize_conversation
from modules.utils import show_title


def show_summary_screen(config, llm_client, elevenlabs_client):
    photos = st.session_state["photos"]
    messages = st.session_state["messages"]

    # Make the summary once (Streamlit reruns this script, and we don't want a new summary each time)
    if "summary" not in st.session_state:
        with st.spinner("Putting together your story..."):
            summary = summarize_conversation(llm_client, config, messages)
            # Make sure there's exactly one word per photo, in case the LLM returned too few or too many
            words = (summary["photo_words"] + [""] * len(photos))[: len(photos)]
            st.session_state["summary"] = {"photo_words": words, "overall_summary": summary["overall_summary"]}
            st.session_state["summary_png"] = make_summary_image(photos, words, summary["overall_summary"])
    summary = st.session_state["summary"]

    # The montage: each photo with its word underneath
    show_title("Your Journey", font_size=124)
    for column, photo, word in zip(st.columns(len(photos)), photos, summary["photo_words"]):
        with column:
            # Without this container, a photo narrower than the column sits at the left edge
            with st.container(horizontal_alignment="center"):
                st.image(photo["image"])
            st.markdown(f"### {word}", text_alignment="center")
    st.space("medium")
    st.markdown(f'<div style="font-size: 22px; text-align: center">{summary["overall_summary"]}</div>', unsafe_allow_html=True)
    st.space("medium")

    _, center, _ = st.columns(3)
    center.download_button(
        "Download",
        data=st.session_state["summary_png"],
        file_name="your-journey.png",
        mime="image/png",
        on_click="ignore",  # Downloading doesn't need to rerun the app
        width="stretch",
    )

    # The spoken goodbye, once. It's added to the conversation with what's on screen, so the interviewer can refer to it.
    if "goodbye_said" not in st.session_state:
        st.session_state["goodbye_said"] = True
        on_screen = (
            "On screen now, the student sees one word for each photo: "
            + ", ".join(f"{photo['caption']}: {word}" for photo, word in zip(photos, summary["photo_words"]))
            + f". And this summary: {summary['overall_summary']}"
        )
        goodbye_instruction = f"{config['INSTRUCTION_GOODBYE']}\n\n{on_screen}"
        with st.spinner(text=""):
            reply = ask_interviewer(llm_client, config, messages, goodbye_instruction)
            audio = text_to_speech(elevenlabs_client, reply, config)
        play_audio(audio)
