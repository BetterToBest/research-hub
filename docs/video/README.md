# Wiki explainer video

- `script.md`: first-draft script and storyboard (the current wording is in `draft/transcript.md`).
- `src/`: `scenes.json` (narration and scene order), `timing.json` (length of each spoken sentence) and `render.py` (draws every frame with Pillow; frames are encoded with ffmpeg and mixed with the narration audio). Set `NOCAP=1` to leave captions off the picture.
- `draft/`: review cut (`explainer.mp4`, narrated, no burned-in captions), WebVTT captions, transcript, poster.

Visuals: original animation made for this video; no stock footage or third-party media.
Narration: an AI voice, Piper "lessac" medium (American English), from the rhasspy/piper-voices set (MIT licence for the voice data and software).
