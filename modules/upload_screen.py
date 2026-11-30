"""The upload screen: the student uploads up to 4 photos, one per age range."""
import streamlit as st

from modules.image import process_image
from modules.interview_screen import start_interview
from modules.utils import show_title

# CSS (styling) for this screen
UPLOAD_SCREEN_CSS = """
<style>
/* Hide the file uploader's hints about '200MB' and file types */
div[data-testid="stFileUploaderDropzoneInstructions"],
div[data-testid="stFileUploaderDropzone"] {
    display: none !important;
}
/* Center the upload buttons */
[data-testid="stFileUploaderDropzone"] {
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}
/* Make uploaded photos fit their space without scrollbars.
   ".st-key-upload_grid" limits this to the grid's container (key="upload_grid" below),
   so it can't affect photos on the next screen while this screen is being cleared away. */
.st-key-upload_grid img {
    max-height: 185px;
    width: auto !important;
    max-width: 100%;
    border-radius: 18px;
}
</style>
"""


def show_upload_screen(config):
    show_title("Your Journey", font_size=124)
    st.markdown(
        '<div style="text-align: center; font-size: 22px">Please upload photos from different times in your life.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(UPLOAD_SCREEN_CSS, unsafe_allow_html=True)
    st.space(size="large")

    # A 2x2 grid, one spot ("slot") per age range. The key lets the CSS above target this grid only.
    with st.container(key="upload_grid"):
        row1 = st.columns(2, gap="large")
        row2 = st.columns(2, gap="large")
        for slot, (column, caption) in enumerate(zip(row1 + row2, config["IMAGE_CAPTIONS"])):
            with column:
                show_upload_slot(slot, caption, config)
                st.space(size="large")

    st.space(size="small")
    _, _, center, _, _ = st.columns(5)
    if center.button("Continue", width=150):
        # Keep only the slots that have a photo, in age order
        photos = [upload for upload in st.session_state["uploads"] if upload is not None]
        if photos:
            start_interview(photos, config)
            st.rerun()
        else:
            st.warning("Please upload at least one photo before continuing.")


def show_upload_slot(slot, caption, config):
    """One age range: its caption, then either an upload button or the photo uploaded there."""
    st.markdown(f'<div style="font-size: 28px; margin-bottom: 22px">{caption}</div>', unsafe_allow_html=True, text_alignment="center")
    upload = st.session_state["uploads"][slot]

    if upload is None:
        uploaded_file = st.file_uploader(
            label=caption,
            label_visibility="hidden",
            type=config["IMAGE_TYPES"],
            key=f"uploader_{slot}_{st.session_state['widget_version']}",
        )
        if uploaded_file:
            processed = process_image(uploaded_file, slot, config)
            if processed is None:
                # The error stays on screen until the student removes the file and picks another
                st.error("Sorry, a problem occurred loading your image file. Could you try another image?")
            else:
                st.session_state["uploads"][slot] = {"caption": caption, "image": processed["image"], "jpeg": processed["jpeg"]}
                st.rerun()  # Redraw, so the photo replaces the upload button
    else:
        with st.container(height=200, horizontal_alignment="center", vertical_alignment="center", border=False):
            st.image(upload["image"])
