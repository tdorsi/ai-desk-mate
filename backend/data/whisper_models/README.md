# Whisper STT models

Voice input uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper).
Models are **not committed** to the repo — they are large (~75 MB for `base`,
~500 MB for `small`, several GB for `large-v3`).

## Auto-download

You do **not** need to download anything manually. The first time you use voice
input, faster-whisper downloads the configured model into this directory and
caches it for subsequent runs. The default is `base` (see `STTConfig.model` in
`backend/app/core/config.py`).

## Changing the model

Edit `backend/data/config.yaml` (or `STTConfig` defaults):

```yaml
stt:
  model: base        # tiny | base | small | medium | large-v3
  language: en       # null to auto-detect
  device: cpu        # CPU — the GPU is reserved for a local LLM
  compute_type: int8
```

Larger models are more accurate but slower and use more memory. On CPU, `base`
transcribes a short utterance in ~1 second; `small` is noticeably more accurate
and still fast.

## Notes

- Runs on **CPU** by design (the GPU is reserved for a local llama.cpp model).
- Audio decoding uses the ffmpeg libraries bundled with PyAV — no system ffmpeg
  install is required.
