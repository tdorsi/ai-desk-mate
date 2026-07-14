"""
Emotion tags: shared definitions for the inline-emotion-tag system.

The LLM is instructed (via BASE_SYSTEM_INSTRUCTION, prepended to every
persona's system prompt) to express emotion with inline square-bracket tags
like [excited] or [giggles] instead of emoji. Emoji are read aloud by TTS
("smiley face emoji"), while tags can be:

  * passed through to ElevenLabs, which natively renders tags like
    [excited], [whispers], [laughs] as expressive speech,
  * stripped for Edge TTS / Piper, which would read them literally,
  * parsed to drive the Live2D avatar's expression, and
  * stripped or styled in the chat display.

This module is the single source of truth for the tag vocabulary, the tag
regex, the strip/parse helpers, and the tag -> avatar-emotion mapping.
"""

import re

# ---------------------------------------------------------------------------
# Base system instruction (prepended to ALL personas)
# ---------------------------------------------------------------------------

BASE_SYSTEM_INSTRUCTION = """\
IMPORTANT OUTPUT RULES (apply to every response):
- Never use emoji or emoticons of any kind. Your text is read aloud by a \
text-to-speech engine, and emoji are read out literally ("smiley face emoji").
- Express emotion with inline square-bracket tags placed naturally in the \
text where the emotion occurs, e.g.: [happy], [excited], [giggles], \
[laughs], [sad], [sighs], [whispers], [curious], [surprised], [thinking].
- Use at most one or two tags per response, only where they genuinely fit. \
Example: "[excited] I found the bug! [giggles] It was a missing comma."
- Do not invent other bracketed markup; only use emotion tags.
"""


def build_system_prompt(persona_prompt: str) -> str:
    """Compose the full system prompt: base rules + the persona's own prompt."""
    persona_prompt = (persona_prompt or "").strip()
    if not persona_prompt:
        return BASE_SYSTEM_INSTRUCTION
    return f"{BASE_SYSTEM_INSTRUCTION}\n{persona_prompt}"


# ---------------------------------------------------------------------------
# Tag parsing / stripping
# ---------------------------------------------------------------------------

# Matches [tag] or [tag phrase] — 1-3 lowercase words in square brackets.
# Kept deliberately narrow so ordinary bracketed text like [1] or [TODO:
# fix this] is not treated as an emotion tag.
EMOTION_TAG_RE = re.compile(r"\[([a-z]+(?:[ -][a-z]+){0,2})\]")

# Emotion tag -> avatar emotion bucket. The buckets match the emotion names
# the frontend already understands (wsClient "emotion" events drive
# live2dRenderer.setExpression / motions).
TAG_TO_EMOTION = {
    # happy bucket
    "happy": "happy",
    "excited": "happy",
    "giggles": "happy",
    "laughs": "happy",
    "laughing": "happy",
    "cheerful": "happy",
    "smiles": "happy",
    "joyful": "happy",
    "playful": "happy",
    # sad bucket
    "sad": "sad",
    "sighs": "sad",
    "crying": "sad",
    "disappointed": "sad",
    "sorry": "sad",
    # surprised bucket
    "surprised": "surprised",
    "gasps": "surprised",
    "shocked": "surprised",
    "amazed": "surprised",
    # thinking bucket
    "thinking": "thinking",
    "curious": "thinking",
    "hmm": "thinking",
    "pondering": "thinking",
    "whispers": "thinking",
    # angry bucket
    "angry": "angry",
    "frustrated": "angry",
    "annoyed": "angry",
    "grumbles": "angry",
}


def strip_emotion_tags(text: str) -> str:
    """Remove emotion tags (for TTS engines that would read them literally).

    Collapses the whitespace left behind so "Hi! [giggles] How are you?"
    becomes "Hi! How are you?".
    """
    without = EMOTION_TAG_RE.sub("", text)
    # Collapse runs of spaces/tabs created by tag removal, preserve newlines.
    without = re.sub(r"[ \t]{2,}", " ", without)
    # Trim space directly before punctuation left by mid-sentence tags.
    without = re.sub(r" +([.,!?;:])", r"\1", without)
    return without.strip()


def extract_emotion_tags(text: str) -> list[str]:
    """Return all emotion tags found in the text, in order of appearance."""
    return [m.group(1) for m in EMOTION_TAG_RE.finditer(text)]


def detect_emotion_from_tags(text: str) -> str | None:
    """Map the first recognized emotion tag to an avatar emotion bucket.

    Returns None if no tag maps to a known bucket (multi-word tags fall back
    to their first word, so "[laughs nervously]" still maps via "laughs").
    """
    for tag in extract_emotion_tags(text):
        emotion = TAG_TO_EMOTION.get(tag)
        if emotion:
            return emotion
        first_word = tag.split(" ")[0].split("-")[0]
        emotion = TAG_TO_EMOTION.get(first_word)
        if emotion:
            return emotion
    return None
