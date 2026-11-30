# For agents
* See DESIGN-DOC.md and CLAUDE.md

# Reminders
* Components used 
    * Speech to Text: ElevenLabs API (ELEVENLABS_API_KEY_DEV key in .env)
    * LLM: Anthropic API (ANTHROPIC_API_KEY in .env)
    * Text to speech: ElevenLabs API (ELEVENLABS_API_KEY_DEV key in .env)
* Where things are
    * `app.py`: starts the app and switches between the three screens
    * `modules/upload_screen.py`, `modules/interview_screen.py`, `modules/summary_screen.py`: one file per screen
    * `modules/llm.py`, `modules/audio.py`, `modules/image.py`: talking to the LLM, speech, and photo processing
    * `config.yml`: settings and the prompts sent to the LLM
* Debug mode
    * Saves each image as sent to the LLM (JPG, optimized if necessary for `LLM_MAX_IMAGE_SIZE` and `LLM_MAX_IMAGE_DIMENSION`) to `final_image_<slot>.jpg`
* Global fonts etc: in `.streamlit/config.toml`

# Run locally
1. Install `uv` on your machine if necessary
2. In parent directory, run `uv sync`.
3. In this directory, in a terminal, run `uv run streamlit run app.py`. 
4. Open the link that's printed in the terminal in your browser.

Notes  
* Logs show up in the terminal
* To run in DEBUG mode locally, set `DEBUG: TRUE` in `config.yml`, or set the environment variable `YOUR_STORY_DEBUG_MODE=true` (which overrides config.yml)


# Deploy on Streamlit Community Cloud

* The app is set up to deploy to Streamlit Community Cloud. The free plan allows 1 private app.
* The deployment is synchronized to the GitHub repo. When a new PR is merged to `main`, the deployed web app is updated. So if you want to change the deployed version, just merge a PR!.
* To manage the deployed web app, visit https://share.streamlit.io/. 
    - Always ensure the app is Private, not Public. Only specified people should be able to access
    - You determine who has access to the app
    - The app admin includes the secrets needed `ANTHROPIC_API_KEY` and `ELEVENLABS_API_KEY_DEV` under the UI's app Settings/Secrets, which exposes environment variables just like the local app uses
    - To run in DEBUG mode, set the secret `YOUR_STORY_DEBUG_MODE` to `true` in the Admin UI (`false` turns it off)
    - Logs show up in the right sidebar, click Manage app on bottom right