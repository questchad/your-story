"""The interview screen: the interviewer asks about each photo in turn.

For each photo:
  1. The interviewer identifies the photo and asks "Is that right?" (This doesn't count as one of the questions.)
  2. The student answers, and the interviewer asks a follow-up question, up to MAX_QUESTIONS_PER_IMAGE times.
  3. After the student answers the last follow-up, or presses "Skip to next photo", we move to the next photo.
After the last photo, we go to the summary screen.

Whose turn is it? st.session_state["interviewer_instruction"] tells us. When it holds an instruction, the
interviewer speaks next. When it's None, the interviewer has spoken and we're waiting for the student.
"""
import streamlit as st

from modules.audio import play_audio, text_to_speech, transcribe
from modules.llm import ask_interviewer, photo_message
from modules.utils import show_title

# CSS (styling) for this screen
INTERVIEW_SCREEN_CSS = """
<style>
/* Keep the photo short enough that the mic fits on screen without scrolling.
   40vh means 40% of the height of the browser window.
   ".st-key-interview_photo" limits this to the photo's container (key="interview_photo" below),
   so it can't clash with the upload screen's photo styling while that screen is being cleared away. */
.st-key-interview_photo img {
    max-height: 40vh;
    width: auto !important;
    max-width: 100%;
    border-radius: 18px;
}
</style>
"""


def start_interview(photos, config):
    st.session_state["photos"] = photos
    st.session_state["stage"] = "interview"
    start_photo(0, config)


def start_photo(photo_num, config):
    """Move to photo number photo_num (counting from 0), and set up the interviewer to introduce it."""
    photos = st.session_state["photos"]
    photo = photos[photo_num]
    st.session_state["photo_num"] = photo_num
    st.session_state["questions_asked"] = 0
    st.session_state["messages"].append(photo_message(photo))

    age = "their present age" if photo["caption"] == "Current" else photo["caption"]
    if photo_num == 0:
        if len(photos) == 1:
            image_or_images = "this image that's meaningful to you."
        else:
            image_or_images = "these images that are meaningful to you. Let's talk about the first one."
        instruction = (
            config["INSTRUCTION_WELCOME"]
            .replace("[[IMAGE OR IMAGES]]", image_or_images)
            .replace("[[AGE FOR IMAGE]]", age)
        )
    else:
        instruction = config["INSTRUCTION_NEXT_PHOTO"].replace("[[AGE FOR IMAGE]]", age)
    st.session_state["interviewer_instruction"] = instruction


def go_to_next_photo(config):
    next_photo_num = st.session_state["photo_num"] + 1
    if next_photo_num < len(st.session_state["photos"]):
        start_photo(next_photo_num, config)
    else:
        st.session_state["stage"] = "summary"


def show_interview_screen(config, llm_client, elevenlabs_client):
    photos = st.session_state["photos"]
    photo_num = st.session_state["photo_num"]
    messages = st.session_state["messages"]
    is_last_photo = photo_num == len(photos) - 1

    # Show the photo first, so it's on screen before the slower steps below
    st.markdown(INTERVIEW_SCREEN_CSS, unsafe_allow_html=True)
    _, middle, _ = st.columns([0.1, 0.8, 0.1])
    with middle:
        show_title(photos[photo_num]["caption"], font_size=84)
        # Without this container, a photo narrower than the column sits at the left edge
        # The key lets the CSS above target this photo only
        with st.container(horizontal_alignment="center", key="interview_photo"):
            st.image(photos[photo_num]["image"])
        st.space("large")

    # The interviewer's turn
    if st.session_state["interviewer_instruction"]:
        with st.spinner(text=""):
            reply = ask_interviewer(llm_client, config, messages, st.session_state["interviewer_instruction"])
            st.session_state["interviewer_instruction"] = None
            audio = text_to_speech(elevenlabs_client, reply, config)
        # Starts playing, and keeps playing after this run ends, while the student sees the mic below
        play_audio(audio)

    # The student's turn
    if photo_num == 0:
        # By the second photo, the student knows how the mic works
        st.markdown("Click the microphone to start speaking. Click again when you've finished.", text_alignment="center")
    recording = st.audio_input(
        label="Record your answer",
        label_visibility="hidden",
        sample_rate=config["SAMPLE_RATE"],
        # A new key gives a fresh, empty recorder. widget_version goes up after each answer.
        key=f"mic_{st.session_state['widget_version']}",
    )
    if st.button("Finish" if is_last_photo else "Skip to next photo"):
        # Tell the interviewer what happened. (The API also needs a student message before the next instruction.)
        messages.append({"role": "user", "content": config["SKIP_MESSAGE"]})
        go_to_next_photo(config)
        st.rerun()

    if recording:
        with st.spinner(text=""):
            answer = transcribe(elevenlabs_client, recording, config)
        messages.append({"role": "user", "content": answer.strip() or "[The student's recording was silent.]"})
        st.session_state["widget_version"] += 1

        if st.session_state["questions_asked"] < config["MAX_QUESTIONS_PER_IMAGE"]:
            st.session_state["questions_asked"] += 1
            st.session_state["interviewer_instruction"] = config["INSTRUCTION_CHAT"]
        else:
            go_to_next_photo(config)
        st.rerun()
