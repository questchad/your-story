"""The interview screen: the interviewer asks about each photo in turn.

For each photo:
  1. The interviewer identifies the photo and asks "Is that right?" (This doesn't count as one of the questions.)
  2. The student answers, and the interviewer asks a follow-up question, up to the number set in the sidebar
     (st.session_state["max_questions_per_photo"], which starts at MAX_QUESTIONS_PER_IMAGE in config.yml).
  3. After the student answers the last follow-up, or presses "Skip to next photo", we move to the next photo.
After the last photo, we go to the summary screen.

Whose turn is it? The interviewer speaks next if either:
- st.session_state["interviewer_instruction"] holds an instruction (at the start of a photo), or
- st.session_state["new_recording"] holds an answer the student just recorded.
Otherwise, the interviewer has spoken and we're waiting for the student.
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

    # The interviewer's turn: at the start of a photo, or after the student records an answer.
    # One spinner covers it all: transcribing the answer, getting the reply, and making the speech.
    new_recording = st.session_state.pop("new_recording", None)  # Saved by save_recording(), below
    if new_recording or st.session_state["interviewer_instruction"]:
        with st.spinner(text=""):
            if new_recording:
                handle_answer(new_recording, config, elevenlabs_client)
            reply = ask_interviewer(llm_client, config, messages, st.session_state["interviewer_instruction"])
            st.session_state["interviewer_instruction"] = None
            audio = text_to_speech(elevenlabs_client, reply, config)
        # Starts playing, and keeps playing after this run ends, while the student sees the mic below
        play_audio(audio)

    # The student's turn
    if photo_num == 0:
        # By the second photo, the student knows how the mic works
        st.markdown("Click the microphone to start speaking. Click again when you've finished.", text_alignment="center")
    # A new key gives a fresh, empty recorder. save_recording() raises widget_version after each answer.
    mic_key = f"mic_{st.session_state['widget_version']}"
    st.audio_input(
        label="Record your answer",
        label_visibility="hidden",
        sample_rate=config["SAMPLE_RATE"],
        key=mic_key,
        on_change=save_recording,
        args=(mic_key,),  # What Streamlit passes to save_recording()
    )
    # Right-aligned, away from the mic, so it isn't clicked by mistake
    with st.container(horizontal_alignment="right"):
        skip_clicked = st.button("Finish now" if is_last_photo else "Skip to next photo")
    if skip_clicked:
        # Tell the interviewer what happened. (The API also needs a student message before the next instruction.)
        messages.append({"role": "user", "content": config["SKIP_MESSAGE"]})
        go_to_next_photo(config)
        st.rerun()


def save_recording(mic_key):
    """Save the student's recording as soon as they finish it.

    This is a "callback": Streamlit runs it right when the recording changes, before rerunning the script.
    Saving the recording here, rather than handling it where the mic is drawn, lets the next run transcribe it,
    get the interviewer's reply, and make the speech, all in one run under one spinner.
    """
    st.session_state["new_recording"] = st.session_state[mic_key]
    st.session_state["widget_version"] += 1  # The next mic gets a new key, so it starts empty


def handle_answer(recording, config, elevenlabs_client):
    """Transcribe the student's answer, add it to the conversation, and set up what the interviewer does next."""
    answer = transcribe(elevenlabs_client, recording, config)
    st.session_state["messages"].append({"role": "user", "content": answer.strip() or "[The student's recording was silent.]"})

    if st.session_state["questions_asked"] < st.session_state["max_questions_per_photo"]:  # Set in the sidebar
        st.session_state["questions_asked"] += 1
        st.session_state["interviewer_instruction"] = config["INSTRUCTION_CHAT"]
    else:
        # Done with this photo. The next photo, or the summary, needs a fresh screen, so start a new run.
        go_to_next_photo(config)
        st.rerun()
