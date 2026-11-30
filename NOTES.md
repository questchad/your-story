# Notes
Decisions made while building this prototype, newest first. For what the app does and why, see DESIGN-DOC.md.

## 2026-11-30: Questions per photo is a sidebar setting, kept across Restart
`st.number_input(key="max_questions_per_photo")` in the sidebar replaces the fixed `MAX_QUESTIONS_PER_IMAGE`, which is now only its starting value. `start_fresh_session()` saves it before clearing session state and puts it back after, so it survives Restart. Reloading the page starts a new Streamlit session, so it goes back to the config value. Restart is now an `on_click` callback: Streamlit doesn't allow setting a widget's value after the widget is drawn in the same run, and the setting box is drawn above the Restart button. Callbacks run before anything is drawn.

## 2026-11-30: Back to eleven_flash_v2_5 for the interviewer's voice
After testing `eleven_v4_turbo` (entry below), we went back to `eleven_flash_v2_5`, because its voice sounded better. Text normalization stays on (`TTS_TEXT_NORMALIZATION: "on"`). The occasional repeated last words may come back. Trying other TTS models is in TODO.md.

## 2026-11-30: Try eleven_v4_turbo for the interviewer's voice, with text normalization on
`eleven_flash_v2_5` sometimes spoke the last few words twice ("that right, that right"). The logged text was correct, and our player can only repeat a whole clip, so the repeat is probably in the generated audio. Trying `eleven_v4_turbo`, which ElevenLabs' models page calls its most expressive real-time model, at about the same speed (~100ms). Also turned on `apply_text_normalization` (`TTS_TEXT_NORMALIZATION: "on"`), because Flash v2.5 doesn't spell out numbers like "11-15" by default. In config.yml, "on" must stay in quotes: YAML reads a bare `on` as true/false rather than as text. If v4 Turbo doesn't work with the standard text-to-speech request, or the repeats continue, try `eleven_multilingual_v2` (steadier, slower).

## 2026-11-30: Handle each answer in one run, using a mic callback
Submitting a recording used to take two runs, each with its own spinner: one to transcribe, then a rerun to get the LLM reply and speech. That showed up as a double flicker on Community Cloud. Now `st.audio_input` has an `on_change` callback, `save_recording()`, which Streamlit runs before the next run. It only stores the recording in `st.session_state["new_recording"]` and raises `widget_version`, so the next mic starts empty. The next run transcribes, asks the LLM and makes the speech under one spinner. A second run still happens when the answer finishes a photo, because the next photo (or the summary) needs a fresh screen.

## 2026-11-30: Stop the interviewer's speech at the start of every run
The old audio player stays on the page as a hidden leftover while the next run does slow work (LLM, speech), and hiding doesn't silence it. So "Skip to next photo" and "Finish" let the interviewer keep talking into the next screen. `stop_audio()` runs first in every run and pauses all `<audio>` elements, using `st.html(..., unsafe_allow_javascript=True)`, the app's first JavaScript. `st.html` isn't put in an iframe, so the script can reach the page's audio players. Streamlit 1.65 runs its scripts only when the HTML text changes (checked in its frontend code), so a unique id in a comment makes each run's script new. Every rerun means the student acted, so stopping on every run also covers Restart and a student answering while the interviewer is still talking.

## 2026-11-30: Scope each screen's CSS to a keyed container
A screen's `<style>` element stays on the page as a leftover until the next screen's run finishes. Hiding leftovers (below) doesn't stop their CSS from applying. So the upload screen's photo rule (`max-height: 185px`) shrank the first interview photo until the interviewer finished speaking. Now each screen's photo CSS targets only its own container: `st.container(key="upload_grid")` gets the class `.st-key-upload_grid`, and the CSS uses that class. Do the same for any new per-screen CSS.

## 2026-11-30: Hide the previous screen with CSS
While Streamlit reruns the script, elements from the previous run that haven't been redrawn yet stay on the page, grayed out, with the attribute `data-stale="true"` (confirmed in Streamlit 1.65's frontend code). One CSS rule in `apply_app_styles()` hides them: `[data-stale="true"] { display: none }`. This replaces the `st.empty()` placeholder that was emptied at the start of each run, which didn't work after the rewrite. Trade-off: during any rerun, not just screen changes, anything not yet redrawn disappears briefly instead of fading. Watch for this after Streamlit upgrades, because `data-stale` isn't an official, documented API.

## 2026-11-30: Rewrite for simplicity, and finish the prototype flow
**Anthropic SDK instead of LangChain.** The conversation is a plain list in `st.session_state["messages"]`, sent whole to `client.messages.create` each turn. LangChain's agent kept the history in a hidden memory store shared by all users, keyed by a thread ID. Dropped with it: Ollama, local Whisper (which pulled in PyTorch, and couldn't run on Community Cloud anyway), sounddevice, soundfile, mutagen. The app now uses ElevenLabs for both speech directions, and Claude only.

**Instructions are mid-conversation `system` messages.** "Ask a follow-up", "move to the next photo" and so on are sent with `role: "system"`, so `user` messages hold only the student's photos and words. The API requires each system message to come right after a user message. That's why "Skip to next photo" adds a user message (`SKIP_MESSAGE`): without it, a skip would leave the interviewer's question as the last message. The interviewer's replies are stored as the full response content (including hidden thinking blocks), as the API asks.

**No `sleep()` while audio plays.** Each run ends with the hidden audio player and the mic both on screen, and there's no `st.rerun()` after playing, so the audio isn't cut off. The next rerun happens only when the student submits a recording or presses a button. Trade-off: the student can start recording while the interviewer is still speaking. This replaces the welcome A/B stages and the audio-length calculation. Not yet tested on Community Cloud, where the old sleep approach took a lot of work to get right.

**Three stages: `upload`, `interview`, `summary`.** One file per screen in `modules/`. Photos are a list of dicts (`caption`, `image` for display, `jpeg` for the LLM), indexed from 0, which replaces the `image_for_llm_<1-4>` keys whose 1-based numbering caused the "Age 11-15" bug. Whose turn it is in the interview is tracked by `interviewer_instruction` (set = interviewer speaks next).

**"Is that right?" doesn't count as a question.** Each photo gets the identification question plus up to `MAX_QUESTIONS_PER_IMAGE` follow-ups. The "Skip to next photo" button says "Finish" on the last photo. A recording in progress when it's pressed is discarded.

**Summary.** One request with structured output (`output_config.format`, a JSON schema) returns one word per photo and a 1-2 sentence overall summary. It isn't stored in the conversation. Instead, the goodbye instruction includes what's on screen, so the interviewer can refer to it. The download is a PNG drawn with Pillow (no new dependency), using Pillow's built-in font, which covers a limited character set.

**Restart** clears all of session state, except `widget_version`, a counter in every widget key. Raising it gives every uploader and mic a new key, so Streamlit draws them empty.

**Smaller choices.** `LLM_EFFORT: low` keeps replies quick (Sonnet 5.5 thinks before every reply, and its default effort is high). Top-level `cache_control` turns on prompt caching, since every request repeats the whole conversation and its photos. Photos are rotated upright from their EXIF data. The `platform.system()` log flushing was dropped: because of a bug it never ran, so the app has always worked without it. If Community Cloud logs turn out to be missing or delayed, bring it back.

## 2026-11-30: Separate config settings for the speech models
`TTS_MODEL` (text to speech, the interviewer's voice) and `STT_MODEL` (speech to text, transcribing the student) are now two settings in `config.yml`. Before, the TTS model was stored under the name `STT_MODEL`, and the STT model was hard-coded in `app.py`.
