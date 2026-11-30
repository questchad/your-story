"""Your Journey: a spoken conversation about photos from a student's life. See DESIGN-DOC.md.

The app has three screens, called stages. st.session_state["stage"] holds the current one:
  1. "upload":    the student uploads up to 4 photos from different ages     (modules/upload_screen.py)
  2. "interview": the interviewer asks about each photo in turn              (modules/interview_screen.py)
  3. "summary":   one word per photo, a short summary, and a spoken goodbye  (modules/summary_screen.py)

How Streamlit works: it runs this whole script from top to bottom every time the student does something
(uploads a photo, clicks a button, finishes a recording). Anything we need to remember between runs goes in
st.session_state, a dictionary that survives reruns. st.rerun() starts a new run right away, which we use
after changing what should be on screen.
"""
from dotenv import load_dotenv
from loguru import logger
import streamlit as st

from modules.audio import load_elevenlabs_client
from modules.interview_screen import show_interview_screen
from modules.llm import load_llm_client
from modules.summary_screen import show_summary_screen
from modules.upload_screen import show_upload_screen
from modules.utils import load_config, set_background

# Must come before anything else is drawn
st.set_page_config(page_title="Your Journey", page_icon="🤳", initial_sidebar_state="collapsed")


def start_fresh_session(config):
    """Forget everything from any earlier session, and go to the upload screen."""
    # Widget keys (uploaders, mic) include widget_version. Raising it gives every widget a new key,
    # which makes Streamlit draw it fresh and empty. It's kept across restarts, so keys never repeat.
    widget_version = st.session_state.get("widget_version", 0) + 1
    st.session_state.clear()
    st.session_state["widget_version"] = widget_version

    st.session_state["stage"] = "upload"
    st.session_state["uploads"] = [None] * len(config["IMAGE_CAPTIONS"])  # One per age range; None means empty
    st.session_state["photos"] = []  # The uploaded photos, in age order. Set when the interview starts.
    st.session_state["photo_num"] = 0  # Which photo we're discussing, counting from 0
    st.session_state["questions_asked"] = 0  # Follow-up questions asked about the current photo
    st.session_state["messages"] = []  # The conversation with the LLM (see modules/llm.py)
    st.session_state["interviewer_instruction"] = None  # See modules/interview_screen.py


def main():
    load_dotenv()  # Load API keys from the .env file into environment variables
    config = load_config()
    llm_client = load_llm_client()
    elevenlabs_client = load_elevenlabs_client()

    if "stage" not in st.session_state:
        start_fresh_session(config)

    set_background()
    with st.sidebar:
        if st.button("Restart", type="primary"):
            logger.info("Restarting")
            start_fresh_session(config)
            st.rerun()

    logger.info(
        f"Stage: {st.session_state['stage']}. Photo {st.session_state['photo_num'] + 1}, "
        f"follow-up questions asked: {st.session_state['questions_asked']} of {config['MAX_QUESTIONS_PER_IMAGE']}"
    )

    # Draw each screen inside one placeholder, and empty it first. This clears the previous screen
    # right away, instead of leaving it showing (grayed out) while the new screen does slow work.
    page = st.empty()
    page.empty()
    with page.container():
        match st.session_state["stage"]:
            case "upload":
                show_upload_screen(config)
            case "interview":
                show_interview_screen(config, llm_client, elevenlabs_client)
            case "summary":
                show_summary_screen(config, llm_client, elevenlabs_client)


if __name__ == "__main__":
    main()
