"""
ai_pipeline.py — Gemini API (narration + character chat), Edge TTS, faster-whisper STT
"""

import asyncio
import logging
import os
import tempfile
import time

import google.generativeai as genai
import edge_tts
from faster_whisper import WhisperModel

log = logging.getLogger(__name__)


class AIPipeline:
    """
    Handles all AI operations:
    - Gemini: scene narration generation + in-character responses
    - Edge TTS: text → speech audio file
    - faster-whisper: mic audio → text
    """

    def __init__(self, api_key: str, whisper_model: str = "base"):
        # Configure Gemini
        genai.configure(api_key=api_key)
        self.gemini = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            generation_config={
                "temperature": 0.8,
                "max_output_tokens": 300,
            }
        )
        log.info("Gemini API configured.")

        # Load Whisper model
        log.info(f"Loading Whisper model '{whisper_model}'...")
        self.whisper = WhisperModel(
            whisper_model,
            device="cpu",
            compute_type="int8"   # int8 quantization for Pi performance
        )
        log.info("Whisper model loaded.")

        # TTS voice (set in config)
        self.tts_voice = None   # Set via set_voice()

    def set_voice(self, voice: str):
        self.tts_voice = voice

    # ─── Narration ────────────────────────────────────────────────────────────

    def generate_narration(self, scene_prompt: str) -> str:
        """
        Calls Gemini to generate scene narration text from a scene prompt.
        Returns the narration string.
        """
        log.info("Generating scene narration via Gemini...")
        try:
            response = self.gemini.generate_content(scene_prompt.strip())
            text = response.text.strip()
            log.info(f"Narration generated: {text[:80]}...")
            return text
        except Exception as e:
            log.error(f"Gemini narration error: {e}")
            return "Once upon a time, Sippi and her Grandfather had a wonderful adventure together."

    # ─── Character Conversation ────────────────────────────────────────────────

    def get_character_response(
        self,
        character: dict,
        scene_context: str,
        user_message: str,
        conversation_history: list
    ) -> str:
        """
        Generates an in-character response from Gemini.
        conversation_history: list of {"role": "user"/"model", "parts": [text]}
        Returns response text string.
        """
        system = (
            character["system_prompt"].strip()
            + f"\n\nCurrent scene context: {scene_context}"
        )

        # Build message list: system + history + new user message
        messages = []

        # Inject system prompt as the first user turn (Gemini approach)
        if not conversation_history:
            messages.append({
                "role": "user",
                "parts": [f"[System instructions — follow these always]\n{system}\n\n"
                          f"The child says: {user_message}"]
            })
        else:
            # Prepend system to first message
            first = conversation_history[0].copy()
            first["parts"] = [
                f"[System instructions — follow these always]\n{system}\n\n"
                + first["parts"][0]
            ]
            messages = [first] + conversation_history[1:]
            messages.append({"role": "user", "parts": [user_message]})

        try:
            chat = self.gemini.start_chat(history=messages[:-1])
            response = chat.send_message(messages[-1]["parts"][0])
            text = response.text.strip()
            log.info(f"{character['name']} responds: {text[:80]}...")
            return text
        except Exception as e:
            log.error(f"Gemini character response error: {e}")
            return f"Oh! I am a little shy right now. Can you ask me again?"

    # ─── Text-to-Speech ────────────────────────────────────────────────────────

    def speak(self, text: str, voice: str = None) -> str:
        """
        Converts text to speech using Edge TTS.
        Saves to a temp WAV file and returns the file path.
        The caller is responsible for playing and deleting the file.
        """
        voice = voice or self.tts_voice or "en-IN-NeerjaNeural"
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        tmp.close()
        output_path = tmp.name

        log.info(f"Edge TTS: '{text[:50]}...' → {output_path}")

        async def _tts():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(output_path)

        asyncio.run(_tts())
        return output_path

    # ─── Speech-to-Text ────────────────────────────────────────────────────────

    def transcribe(self, audio_path: str) -> str:
        """
        Transcribes an audio file using faster-whisper.
        Returns the transcribed text string.
        """
        log.info(f"Transcribing audio: {audio_path}")
        try:
            segments, info = self.whisper.transcribe(
                audio_path,
                language="en",
                beam_size=3,
                vad_filter=True,       # Skip silence
                vad_parameters={"min_silence_duration_ms": 500}
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            log.info(f"Transcription: '{text}'")
            return text if text else ""
        except Exception as e:
            log.error(f"Whisper transcription error: {e}")
            return ""
