"""
audio.py — Audio recording (I2C mic via ALSA) and playback (Bluetooth speaker)
"""

import logging
import os
import subprocess
import tempfile
import time
import wave

import pyaudio

log = logging.getLogger(__name__)

# Recording config
RATE     = 16000
CHANNELS = 1
FORMAT   = pyaudio.paInt16
CHUNK    = 1024


class AudioManager:
    """
    Handles:
    - Recording from I2C microphone (via PyAudio / ALSA)
    - Playing audio files through Bluetooth speaker (via aplay/mpg123)
    - TTS voice selection
    """

    def __init__(self, tts_voice: str = "en-IN-NeerjaNeural", mic_device_index: int = None):
        self.tts_voice = tts_voice
        self.mic_device_index = mic_device_index
        self._pa = pyaudio.PyAudio()
        self._resolve_mic()

    def _resolve_mic(self):
        """Auto-detect I2C mic if no device index is specified."""
        if self.mic_device_index is not None:
            return
        count = self._pa.get_device_count()
        for i in range(count):
            info = self._pa.get_device_info_by_index(i)
            name = info.get("name", "").lower()
            if info["maxInputChannels"] > 0:
                log.info(f"Found mic device [{i}]: {info['name']}")
                # Prefer I2S/I2C mic (seeed, googlevoicehat, etc.) if found
                if any(k in name for k in ["i2s", "seeed", "google", "respeaker", "sndrpii2s"]):
                    self.mic_device_index = i
                    log.info(f"Selected I2S mic: [{i}] {info['name']}")
                    return
        # Fallback: use first available input
        for i in range(count):
            info = self._pa.get_device_info_by_index(i)
            if info["maxInputChannels"] > 0:
                self.mic_device_index = i
                log.info(f"Fallback mic device [{i}]: {info['name']}")
                return
        log.warning("No input mic device found!")

    def record(self, duration: float = 5.0) -> str:
        """
        Records audio from the mic for `duration` seconds.
        Saves to a temp WAV file and returns the path.
        """
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        path = tmp.name

        log.info(f"Recording {duration}s from mic device [{self.mic_device_index}]...")

        try:
            stream = self._pa.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=RATE,
                input=True,
                input_device_index=self.mic_device_index,
                frames_per_buffer=CHUNK,
            )
            frames = []
            total_chunks = int(RATE / CHUNK * duration)
            for _ in range(total_chunks):
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)
            stream.stop_stream()
            stream.close()

            # Write WAV
            with wave.open(path, "wb") as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(self._pa.get_sample_size(FORMAT))
                wf.setframerate(RATE)
                wf.writeframes(b"".join(frames))

            log.info(f"Recorded to {path}")
            return path

        except Exception as e:
            log.error(f"Recording error: {e}")
            return None

    def play(self, audio_path: str, block: bool = True):
        """
        Plays an audio file through the default output device (Bluetooth speaker).
        Supports .mp3 (via mpg123) and .wav (via aplay).
        block=True waits for playback to finish.
        """
        if not audio_path or not os.path.exists(audio_path):
            log.warning(f"Audio file not found: {audio_path}")
            return

        ext = os.path.splitext(audio_path)[1].lower()

        if ext == ".mp3":
            cmd = ["mpg123", "-q", audio_path]
        else:
            cmd = ["aplay", "-q", audio_path]

        log.info(f"Playing audio: {audio_path}")
        try:
            if block:
                subprocess.run(cmd, check=True)
            else:
                subprocess.Popen(cmd)
        except FileNotFoundError:
            # Fallback: use paplay
            log.warning("mpg123/aplay not found, trying paplay...")
            subprocess.run(["paplay", audio_path])
        except Exception as e:
            log.error(f"Playback error: {e}")

    def play_and_delete(self, audio_path: str):
        """Plays audio then deletes the temp file."""
        try:
            self.play(audio_path, block=True)
        finally:
            if audio_path and os.path.exists(audio_path):
                os.unlink(audio_path)
                log.debug(f"Deleted temp audio: {audio_path}")

    def cleanup(self):
        self._pa.terminate()
