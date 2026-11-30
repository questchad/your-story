import base64
import os
import yaml

import streamlit as st

@st.cache_data()
def load_config():
    with open("config.yml") as f:
        config = yaml.safe_load(f)
    # The env var, if set, overrides debug mode for Cloud deployment.
    # Env vars are always text, and bool("False") is True in Python (any non-empty text counts as true),
    # so compare the text instead.
    debug_env_var = os.getenv("YOUR_STORY_DEBUG_MODE")
    if debug_env_var is not None:
        config["DEBUG"] = debug_env_var.strip().lower() in ("true", "1", "yes")

    return config


def show_age_header(captions_l):
    age_for_image = captions_l[st.session_state["current_image_idx"]-1]
    st.markdown(
        # Page header
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Great+Vibes&display=swap');
        </style>

        <div style="text-align: center">
        <div style="font-family: 'Great Vibes', cursive; font-size: 84px; font-weight: normal; margin-top: -10px; margin-bottom: 25px;">
            {age_for_image}
        </div>
        """,
        unsafe_allow_html=True,
    )



def set_background():
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: #05182d
        }}
        </style>
        """,
        unsafe_allow_html=True
    )

def get_uploaded_image_indices():
    """Returns sorted list like [1, 2, 4]"""

    return sorted(
        [int(str(key)[-1]) for key in st.session_state.keys() if str(key).startswith("image_for_llm_")]
    )

def initialize_current_image_idx():
    uploaded_image_indices = get_uploaded_image_indices()    
    st.session_state["current_image_idx"] = uploaded_image_indices[0]


def increment_image_idx():
    uploaded_image_indices = get_uploaded_image_indices()
    
    if "current_image_idx" not in st.session_state:
        # Initialize to first uploaded image
        st.session_state["current_image_idx"] = uploaded_image_indices[0]
    
    else:
        # Increment
        remaining_image_indices = [idx for idx in uploaded_image_indices if idx > st.session_state["current_image_idx"]]
        if len(remaining_image_indices)>0:
            st.session_state["current_image_idx"] = remaining_image_indices[0]
