# Wiki explainer video

- `script.md`: first-draft script and storyboard (the current wording is in `draft/transcript.md`).
- `src/`: `scenes.json` (narration and scene order), `timing.json` (length of each spoken sentence) and `render.py` (draws every frame with Pillow; frames are encoded with ffmpeg and mixed with the narration audio). Set `NOCAP=1` to leave captions off the picture.
- `draft/`: review cut (`explainer.mp4`, narrated, no burned-in captions), WebVTT captions, transcript, poster.

Visuals: original animation made for this video; no stock footage or third-party media.

Narration: an AI voice, Kokoro-82M (voice `af_bella`, American English), run with ONNX Runtime from the onnx-community/Kokoro-82M-ONNX files. Kokoro's model weights are released under the Apache 2.0 licence, which permits public and commercial use. The narration is synthetic speech and the video says so.
