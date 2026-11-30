# Notes
Decisions made while building this prototype, newest first. For what the app does and why, see DESIGN-DOC.md.

## 2026-11-30: Separate config settings for the speech models
`TTS_MODEL` (text to speech, the interviewer's voice) and `STT_MODEL` (speech to text, transcribing the student) are now two settings in `config.yml`. Before, the TTS model was stored under the name `STT_MODEL`, and the STT model was hard-coded in `app.py`.
