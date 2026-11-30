from dotenv import load_dotenv
import os
import platform
import sys
import tempfile
from time import perf_counter

import langchain
from langchain.messages import AIMessage
from loguru import logger
import streamlit as st
import streamlit.components.v1 as components

from modules.audio import  load_whisper, text_to_speech, play_speech
from modules.llm import load_agent, create_input, invoke_agent
from modules.stages import initialize_app, display_upload_screen, restart_app
from modules.utils import get_uploaded_image_indices, increment_image_idx, load_config, show_age_header

# Get logs to show up on ST Cloud
if platform.system() == "Linux":
    sys.stdout.flush()

# Must come before the first st. content call, so since audio_player is a global outside main(), this must come first
st.set_page_config(page_title="Your Journey", page_icon="🤳", initial_sidebar_state="collapsed")


@logger.catch
def main():
    load_dotenv()
    config = load_config()

    agent, elevenlabs_client = initialize_app(config)
    if config["STT_FRAMEWORK"] == "whisper":
        whisper_model = load_whisper(config["WHISPER_MODEL"])

    with st.sidebar:
        if st.button(label="Restart", type="primary"):
            restart_app()

    logger.info(f"Stage: {st.session_state['stage']}")
    logger.info(f"Current image: {st.session_state.get('current_image_idx', 'None')}")
    logger.info(f"Follow up questions asked: {st.session_state['questions_asked_about_current_image']} of {config['MAX_QUESTIONS_PER_IMAGE']}")


    # Put the entire app in an initially empty body, so Streamlit will clear the screen each time we change the "stage" and st.rerun
    body = st.empty()
    if st.session_state["stage"] == "waiting_for_upload":
        with body.container(): # NOTE: must be .container, or every item written in body will overwrite the last
            display_upload_screen(config)

    else:        
        body.empty()
        with body.container():   
            _, image_container, _ = st.columns([0.1, 0.8, 0.1])
            audio_player = st.empty() # Create placeholder for player widget, so we can clear as needed

            match st.session_state["stage"]:


                # TODO: This is madness. There must be a better way. It doesn't work great now -- first image should show BEFORE LLM starts describing it, but this is better than it was :/
                # The problem is the sleep in play_speech() blocks ST from fully clearing the Upload screen before single-image chat screen shows and LLM audio starts
                # IIRC that sleep approach took hours or days to get the audio working on Community Cloud
                # Through some iteration, I've 
                #  1. added body, empty at each rereun, and `with` container
                #  2. split into welcome A and B, with a rerun in the middle (hitting body.empty again). 
                #   - Moved the API calls to A, stuff the TTS result in session_state
                #  3. added a spinner (which may help force some refresh idk)

                case "chat_welcome":
                    logger.info("welcome screen, part A: clear uploader screen")
                    logger.info("invoke agent, welcome screen A")

                    # if "image_for_display" in st.session_state:
                    # image_container.image(
                    #     image=st.session_state[f"image_for_display_{st.session_state['current_image_idx']}"],
                    #     # width=""
                    # )
                    # Personalize the instruction
                    count_of_uploaded_images = len(get_uploaded_image_indices())
                    match count_of_uploaded_images:
                        case 0:
                            st.error("Sorry an error occurred. :-( Could you please try uploading the images again?")
                        case 1:
                            image_count_descriptor = "this image that's meaningful to you."
                        case _:
                            image_count_descriptor = "these images that are meaningful to you. Let's talk about the first one."
                    # Image slots are numbered 1-4, but Python lists count from 0, so slot 1 is caption 0
                    age_for_image = config["IMAGE_CAPTIONS"][st.session_state["current_image_idx"]-1]
                    if age_for_image == "Current":
                        age_for_image = "their present age"

                    instruction = (
                        config["INSTRUCTION_WELCOME"]
                        .replace("[[IMAGE OR IMAGES]]", image_count_descriptor)
                        .replace("[[AGE FOR IMAGE]]", age_for_image)
                    )

                    with st.spinner(text=""):
                        agent_message = invoke_agent(
                            agent,
                            create_input(agent_instruction=instruction, add_image=True, system_role=config["SYSTEM_ROLE"]),
                            debug=config["DEBUG"]
                        )

                        st.session_state["tts_response"] = text_to_speech(elevenlabs_client, agent_message, config)
                        

                    st.session_state["stage"] = "chat_welcome_B"
                    st.rerun()

                case "chat_welcome_B":
                    logger.info("welcome screen, part B: rest of welcome screen")

                    play_speech(audio_player, st.session_state["tts_response"])

                    # TODO: This doesn't do anything now since we immediately go to next screen and show the same thing
                    # with image_container:
                    #     show_age_header(config["IMAGE_CAPTIONS"])
                    #     # if "image_for_display" in st.session_state:
                    #     st.image(
                    #         image=st.session_state[f"image_for_display_{st.session_state['current_image_idx']}"],
                    #         # width=""
                    #     )

                    st.session_state["stage"] = "waiting_for_user_response"
                    st.rerun()

                case "waiting_for_user_response":
                    with image_container:
                        show_age_header(config["IMAGE_CAPTIONS"])
                        st.image(
                            image=st.session_state[f"image_for_display_{st.session_state['current_image_idx']}"],
                            # width=""
                        )
                        st.space("large")
                        st.space("large")

                    if "mic_id" not in st.session_state:
                        st.session_state["mic_id"] = 100001
                    user_response = st.audio_input(
                        key=st.session_state["mic_id"],
                        label="audio_player",
                        label_visibility="hidden",
                        sample_rate=config["SAMPLE_RATE"]
                    )
                    if user_response:
                        st.session_state["user_recording"] = user_response
                        # Always transcribe the answer, even the last one, so the LLM hears it
                        st.session_state["stage"] = "agent_respond"
                        st.session_state["mic_id"] += 1
                        st.rerun()

                case "agent_respond":
                    with image_container:
                        show_age_header(config["IMAGE_CAPTIONS"])
                        st.image(
                            image=st.session_state[f"image_for_display_{st.session_state['current_image_idx']}"],
                            # width=""
                        )

                    if not st.session_state["user_recording"]:
                        st.error("Error. No user recording")
                        return
                    if config["DEBUG"]:
                        st.write("Debug: Playback of recorded audio")
                        st.audio(st.session_state["user_recording"])

                    stt_start = perf_counter()
                    if config["STT_FRAMEWORK"] == "whisper":
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
                            tmp_file.write(st.session_state["user_recording"].getvalue())
                            tmp_file_path = tmp_file.name
                        stt_response = whisper_model.transcribe(tmp_file_path)
                        stt_text = stt_response["text"]

                    elif config["STT_FRAMEWORK"] == "elevenlabs":
                        stt_response = elevenlabs_client.speech_to_text.convert(
                            file=st.session_state["user_recording"],
                            model_id=config["STT_MODEL"],
                        )
                        stt_text = stt_response.text

                    stt_end = perf_counter()
                    logger.info(f"STT text: {stt_text}")
                    logger.info(f"STT time: {stt_end - stt_start} seconds")

                    # Out of questions: pass the student's final answer along to the goodbye
                    if st.session_state["questions_asked_about_current_image"] >= config["MAX_QUESTIONS_PER_IMAGE"]:
                        st.session_state["final_user_message"] = stt_text
                        st.session_state["stage"] = "goodbye"
                        st.rerun()

                    prompt_follow_up_chat = (
                        config["INSTRUCTION_CHAT"]
                        .replace("[[questions_asked_about_current_image]]", str(st.session_state["questions_asked_about_current_image"]))
                        .replace("[[questions_remaining]]", str(config["MAX_QUESTIONS_PER_IMAGE"] - st.session_state["questions_asked_about_current_image"]))
                    )

                    agent_message = invoke_agent(
                        agent=agent,
                        input=create_input(
                            agent_instruction=prompt_follow_up_chat,
                            user_message=stt_text,
                            add_image=False
                        ),
                        debug=config["DEBUG"]
                    )

                    tts_response = text_to_speech(elevenlabs_client, agent_message, config)
                    play_speech(audio_player, tts_response)

                    st.session_state["questions_asked_about_current_image"] += 1
                    st.session_state["stage"] = "waiting_for_user_response"
                    st.rerun()

                case "goodbye":
                    with image_container:
                        st.space("large")
                        st.space("large")
                        st.markdown(
                            # Page header
                            f"""
                            <style>
                            @import url('https://fonts.googleapis.com/css2?family=Great+Vibes&display=swap');
                            </style>

                            <div style="text-align: center">
                            <div style="font-family: 'Great Vibes', cursive; font-size: 124px; font-weight: normal; margin-top: -10px; margin-bottom: 25px;">
                                Thank you for doing this activity!
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                    logger.info("invoke_agent: goodbye")
                    agent_message = invoke_agent(
                        agent,
                        create_input(
                            agent_instruction=config["INSTRUCTION_GOODBYE"],
                            user_message=st.session_state.get("final_user_message"),
                            add_image=False
                        ),
                        debug=config["DEBUG"]
                    )
                    tts_response = text_to_speech(elevenlabs_client, agent_message, config)
                    play_speech(audio_player, tts_response)
                    restart_app()


if __name__ == "__main__":
    main()