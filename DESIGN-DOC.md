# Overview
This repository contains a prototype in progress for a Streamlit app that our organization, QuestBridge, may use as part of a college application process. 

# Goal
The app is designed to help us learn about the student's story, their journey, and, if the student goes there, their "distance traveled" -- that's an internal QuestBridge term describing the degree of challenges our students have faced to get where they are. Our target population is high-achieving high school students from low-income backgrounds, and this population often has to overcome more challenges to reach the level of achievement they have, compared to students from higher-income backgrounds.

The output is not a measurement. It's a new way for students to tell their story. In the conversation, things may just surface, and this context will help QuestBridge and our college partners better understand the applicant and their story. 

# App
1. A student will upload up to 4 photos (1+) representing different time periods in their life. They get to choose the photos. They don't need to be about challenges or show themselves.
2. Then an LLM with voice chat will ask them questions about the first photo they uploaded, as a springboard to learning about their life. 
    - There is a max # of questions per photo (`config.yml`), or less if the user wants to move on from this photo early. 
3. Then the LLM will ask about the next photo. This process continues until all uploaded photos have been discussed.
4. At the end, the LLM delivers a screen with the following
    - 1 word summarizing each photo, in a montage
    - a 1-2 sentence summary of what they talked about

# Stack
- Anthropic API for the LLM
- ElevenLabs APIs for STT and TTS -- but this will have to change if we go to prod
- Streamlit, deployed to private Community Cloud for testing
