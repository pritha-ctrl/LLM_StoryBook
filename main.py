#!/usr/bin/env python3
"""
Sippi and the Polythene — Interactive Story System
Hardware: Raspberry Pi 4B
Sensors: 4x Reed sensors (GPIO), MPR121 (I2C touch), I2C mic, Bluetooth speaker
AI: Google Gemini API, Edge TTS, faster-whisper
"""

import time
import asyncio
import threading
import logging
import RPi.GPIO as GPIO

from config import (
    REED_PINS, PAGE_CODES, SCENES, CHARACTERS,
    GEMINI_API_KEY, TTS_VOICE, WHISPER_MODEL
)
from sensors import ReedSensorManager, MPR121Manager
from audio import AudioManager
from ai_pipeline import AIPipeline
from state_machine import StoryStateMachine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)


def main():
    log.info("=== Sippi Story System Starting ===")

    # Init hardware
    GPIO.setmode(GPIO.BCM)
    reed_manager   = ReedSensorManager(REED_PINS)
    touch_manager  = MPR121Manager()
    audio_manager  = AudioManager(tts_voice=TTS_VOICE)
    ai_pipeline    = AIPipeline(api_key=GEMINI_API_KEY, whisper_model=WHISPER_MODEL)

    # Init state machine
    story = StoryStateMachine(
        reed_manager=reed_manager,
        touch_manager=touch_manager,
        audio_manager=audio_manager,
        ai_pipeline=ai_pipeline,
        scenes=SCENES,
        characters=CHARACTERS,
        page_codes=PAGE_CODES,
    )

    log.info("System ready. Waiting for user to arrange pages and press READY.")

    try:
        story.run()
    except KeyboardInterrupt:
        log.info("Shutting down...")
    finally:
        GPIO.cleanup()
        audio_manager.cleanup()
        log.info("Goodbye!")


if __name__ == "__main__":
    main()
