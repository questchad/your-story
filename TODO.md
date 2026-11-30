# TODO
Ideas for after this prototype.

* **Move on by voice.** Let the student tell the interviewer, in the voice chat, that they want to move on to the next photo. For the prototype, a "Skip to next photo" button does this instead.

* **Consider using Opus for the summary only.** It's one request, the student is already waiting on a spinner, and staff may read the result. The conversation itself stays on Sonnet, where speed matters more. (Caching is per model, so the summary request wouldn't reuse the conversation's cache.)