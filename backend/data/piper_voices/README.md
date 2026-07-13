# Piper voice models

Local TTS uses [Piper](https://github.com/OTTOMATIC-IO/piper) (the `piper-tts`
package). Voice models are **not committed** to the repo — they are large
(~20–120 MB each) — so download them here once.

Each voice is two files that must sit side by side in this directory:

```
<name>.onnx
<name>.onnx.json
```

## Download the default voice

From the `backend/` directory, with the venv active:

```bash
python -m piper.download_voices en_US-lessac-medium --download-dir data/piper_voices
```

This is the default configured in `TTSConfig.piper_voice`
(`backend/app/core/config.py`).

## Other voices

List and download any voice from the Piper catalogue the same way, e.g.:

```bash
python -m piper.download_voices en_US-amy-medium --download-dir data/piper_voices
python -m piper.download_voices en_GB-alba-medium --download-dir data/piper_voices
```

Any model present in this directory appears automatically in the Settings panel
voice dropdown (voice id = the file name without `.onnx`) when the **Piper
(Local)** provider is selected.

## Notes

- Piper runs on **CPU** in this project (the GPU is reserved for a local
  llama.cpp model). A sentence synthesizes in well under a second.
- `espeak-ng` phonemization data ships inside the `piper-tts` package — no extra
  system install is needed.
