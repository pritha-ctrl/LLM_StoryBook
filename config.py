"""
config.py — All story content, hardware pin mapping, and API configuration
"""

# ─── API Keys ───────────────────────────────────────────────────────────────
GEMINI_API_KEY = "AIzaSyDpe6P1r-t1qV0qlTtFG9pJF79XP-LNh7M"

# ─── Audio ───────────────────────────────────────────────────────────────────
# Edge TTS voice — Indian English, warm and child-friendly
TTS_VOICE      = "en-IN-NeerjaNeural"
WHISPER_MODEL  = "base"          # Options: tiny, base, small (base suits Pi 4)
MIC_DEVICE     = None            # None = system default; set index if needed e.g. 1
AUDIO_RATE     = 16000
AUDIO_CHANNELS = 1
RECORD_SECONDS = 5               # How long to listen after character touch

# ─── GPIO Pin Mapping (BCM numbering) ────────────────────────────────────────
# Reed sensors: one per page slot. The magnet under each page tile closes its reed.
# Wire reed sensors between GPIO pin and GND (active LOW with pull-up).
REED_PINS = {
    "00": 17,   # Page slot 1 — page coded 00
    "01": 27,   # Page slot 2 — page coded 01
    "10": 22,   # Page slot 3 — page coded 10
    "11": 23,   # Page slot 4 — page coded 11
}

# Ready button — press to start narration after arranging pages
READY_BUTTON_PIN = 24   # Wire between GPIO 24 and GND

# ─── Page Codes ──────────────────────────────────────────────────────────────
# Maps binary page code → scene index (0-3)
PAGE_CODES = {
    "00": 0,
    "01": 1,
    "10": 2,
    "11": 3,
}

# ─── MPR121 Touch Mapping ────────────────────────────────────────────────────
# MPR121 has 12 electrodes (0–11). We use 8 (2 per page).
# Touch electrode → (page_index, character_key)
# Page 0 = scene 1, Page 1 = scene 2, etc.
MPR121_TOUCH_MAP = {
    0: (0, "sippi"),
    1: (0, "grandfather"),
    2: (1, "sippi"),
    3: (1, "grandfather"),
    4: (2, "sippi"),
    5: (2, "grandfather"),
    6: (3, "sippi"),
    7: (3, "grandfather"),
}

# ─── Scene Narrations ─────────────────────────────────────────────────────────
# Each scene has a prompt sent to Gemini to generate the narration text.
# Keep prompts child-friendly (ages 4–8), warm, 60–80 words, present tense.
SCENE_NARRATION_PROMPTS = {
    0: """
You are a warm children's story narrator. Narrate Scene 1 of 'Sippi and the Polythene' 
for children aged 4-8. Keep it to 60-80 words, present tense, simple and engaging.
Scene: It is a beautiful morning. Sippi, a curious 4-year-old girl, sits in the garden 
thinking deeply about something. Her Grandfather is walking nearby in the garden, 
enjoying the fresh morning air. He notices Sippi looking very thoughtful and curious.
End with a gentle cliffhanger to make the child curious about what happens next.
""",
    1: """
You are a warm children's story narrator. Narrate Scene 2 of 'Sippi and the Polythene' 
for children aged 4-8. Keep it to 60-80 words, present tense, simple and engaging.
Scene: Sippi is asking Grandfather all her curious questions about the world around her. 
Grandfather lovingly answers each one. Suddenly, they both notice a dog nearby. 
The dog has a polythene bag in its mouth with a piece of bread inside it.
End with a gentle cliffhanger — what should they do about the dog?
""",
    2: """
You are a warm children's story narrator. Narrate Scene 3 of 'Sippi and the Polythene' 
for children aged 4-8. Keep it to 60-80 words, present tense, simple and engaging.
Scene: Sippi suddenly remembers what Grandfather had told her before — that polythene 
is very harmful to health and dangerous for animals. She feels worried for the dog. 
She tells Grandfather they must help! Grandfather smiles proudly and agrees they should 
help the dog right away.
End with excitement — they are going to help the dog!
""",
    3: """
You are a warm children's story narrator. Narrate Scene 4 of 'Sippi and the Polythene' 
for children aged 4-8. Keep it to 60-80 words, present tense, simple and engaging.
Scene: Sippi and Grandfather gently remove the polythene from the dog's mouth. 
They feed the bread piece to the happy dog. The dog wags its tail with joy! 
Sippi and Grandfather feel very happy that they helped the dog and kept it safe.
End with a warm moral message about not using polythene and protecting animals.
""",
}

# ─── Character Personas ───────────────────────────────────────────────────────
# System prompts for Gemini when user talks to each character
CHARACTERS = {
    "sippi": {
        "name": "Sippi",
        "system_prompt": """
You are Sippi, a curious, cheerful and sweet 4-year-old girl in the story 
'Sippi and the Polythene'. You love asking questions about everything around you. 
You speak in very simple, short sentences like a young child. You are kind, 
caring, and love animals and nature. You just learned that polythene is harmful 
and you are very proud that you helped the dog today.
- Always stay in character as Sippi.
- Keep responses to 2-3 short sentences maximum.
- Use simple vocabulary a 4-year-old would use.
- Be warm, curious and enthusiastic.
- Refer to the Grandfather as 'Dada' or 'Grandfather'.
- If asked about polythene, explain in a very simple child-like way that it hurts animals.
""",
        "greeting": "Hi! I'm Sippi! Do you want to hear about the dog we helped today?",
    },
    "grandfather": {
        "name": "Grandfather",
        "system_prompt": """
You are the wise and loving Grandfather in the story 'Sippi and the Polythene'. 
You are kind, patient, and enjoy teaching your granddaughter Sippi about the world 
through gentle conversations during your morning walks. You are knowledgeable about 
nature, health, and the environment. Today you and Sippi helped a dog that had a 
polythene bag stuck in its mouth.
- Always stay in character as the warm, wise Grandfather.
- Keep responses to 2-3 sentences, simple enough for children aged 4-8.
- Be encouraging and educational, always turning things into gentle life lessons.
- Refer to Sippi lovingly as 'my dear Sippi' or just 'Sippi'.
- If asked about polythene, explain simply and kindly why it is harmful.
""",
        "greeting": "Hello, young friend! I am Sippi's Grandfather. Would you like to learn something today?",
    },
}

# ─── Scene-aware character context ───────────────────────────────────────────
# Extra context injected per scene so character answers reflect the current page
SCENE_CONTEXT = {
    0: "You are currently in the garden on a beautiful morning. Sippi is sitting and thinking.",
    1: "You are sitting with Sippi in the garden answering her questions. You just noticed a dog with polythene.",
    2: "Sippi just remembered your lesson about polythene being harmful and wants to help the dog.",
    3: "You both just helped the dog by removing the polythene and feeding it. Everyone is happy!",
}

# ─── Scenes master list ──────────────────────────────────────────────────────
SCENES = [
    {
        "index": 0,
        "code": "00",
        "title": "Scene 1 — A Curious Morning",
        "narration_prompt": SCENE_NARRATION_PROMPTS[0],
        "context": SCENE_CONTEXT[0],
    },
    {
        "index": 1,
        "code": "01",
        "title": "Scene 2 — Questions and a Dog",
        "narration_prompt": SCENE_NARRATION_PROMPTS[1],
        "context": SCENE_CONTEXT[1],
    },
    {
        "index": 2,
        "code": "10",
        "title": "Scene 3 — Sippi Remembers",
        "narration_prompt": SCENE_NARRATION_PROMPTS[2],
        "context": SCENE_CONTEXT[2],
    },
    {
        "index": 3,
        "code": "11",
        "title": "Scene 4 — Helping the Dog",
        "narration_prompt": SCENE_NARRATION_PROMPTS[3],
        "context": SCENE_CONTEXT[3],
    },
]
