"""
state_machine.py — Core story flow logic
States: IDLE → READY_WAIT → NARRATING → CHARACTER_CHAT → (next page or end)
"""

import logging
import time
import os

from config import MPR121_TOUCH_MAP, RECORD_SECONDS

log = logging.getLogger(__name__)


class StoryState:
    IDLE           = "IDLE"           # System starting up
    ARRANGING      = "ARRANGING"      # User arranging pages
    READY_WAIT     = "READY_WAIT"     # Waiting for READY button
    GENERATING     = "GENERATING"     # Gemini generating narration
    NARRATING      = "NARRATING"      # TTS playing narration
    CHAT_WAIT      = "CHAT_WAIT"      # Waiting for character touch
    LISTENING      = "LISTENING"      # Recording user speech
    RESPONDING     = "RESPONDING"     # Gemini + TTS responding
    STORY_COMPLETE = "STORY_COMPLETE" # All pages narrated


class StoryStateMachine:
    """
    Controls the full story experience:
    1. User arranges 4 pages → presses READY
    2. System reads which page is at the reading position (sensor 00)
    3. Narrates that scene
    4. User can touch Sippi or Grandfather to chat with them
    5. User can touch READY again to advance to next page narration
    6. Repeat until all scenes visited
    """

    def __init__(
        self,
        reed_manager,
        touch_manager,
        audio_manager,
        ai_pipeline,
        scenes: list,
        characters: dict,
        page_codes: dict,
    ):
        self.reed    = reed_manager
        self.touch   = touch_manager
        self.audio   = audio_manager
        self.ai      = ai_pipeline
        self.scenes  = scenes
        self.characters  = characters
        self.page_codes  = page_codes

        self.state   = StoryState.IDLE
        self.current_scene_index = None
        self.narrated_scenes = set()
        self.conversation_history = {}  # keyed by (scene_index, char_key)

        # Set TTS voice
        self.ai.set_voice(self.audio.tts_voice)

    # ─── Main Loop ─────────────────────────────────────────────────────────────

    def run(self):
        """Main blocking event loop."""
        self._play_startup_message()
        self.state = StoryState.ARRANGING

        while True:
            if self.state == StoryState.ARRANGING:
                self._handle_arranging()

            elif self.state == StoryState.READY_WAIT:
                self._handle_ready_wait()

            elif self.state == StoryState.GENERATING:
                self._handle_generating()

            elif self.state == StoryState.NARRATING:
                # Narration already played in GENERATING — jump to chat wait
                self.state = StoryState.CHAT_WAIT

            elif self.state == StoryState.CHAT_WAIT:
                self._handle_chat_wait()

            elif self.state == StoryState.LISTENING:
                self._handle_listening()

            elif self.state == StoryState.STORY_COMPLETE:
                self._handle_story_complete()
                break

            time.sleep(0.05)

    # ─── State Handlers ─────────────────────────────────────────────────────────

    def _handle_arranging(self):
        """
        Waits for user to arrange pages.
        Shows which pages are detected, then waits for READY.
        """
        log.info("[ARRANGING] Waiting for pages to be placed...")
        self._speak("Please arrange your story pages and press the ready button when done.")
        self.state = StoryState.READY_WAIT

    def _handle_ready_wait(self):
        """Blocks until READY button pressed."""
        log.info("[READY_WAIT] Waiting for READY button...")
        self.reed.wait_for_ready()

        # Read which page is at the primary reading position (slot 00)
        active = self.reed.read_active_pages()
        log.info(f"Active reed sensors: {active}")

        # The page sitting in slot 00 determines which scene to narrate
        page_code = self._get_page_at_reading_position()

        if page_code is None:
            log.warning("No page detected at reading position (slot 00). Please place a page.")
            self._speak("I cannot detect a page. Please make sure a page is placed correctly.")
            return  # Stay in READY_WAIT

        scene_index = self.page_codes.get(page_code)
        if scene_index is None:
            log.warning(f"Unknown page code: {page_code}")
            return

        self.current_scene_index = scene_index
        log.info(f"Page code {page_code} → Scene {scene_index}: {self.scenes[scene_index]['title']}")
        self.state = StoryState.GENERATING

    def _handle_generating(self):
        """Generates narration via Gemini and plays it."""
        scene = self.scenes[self.current_scene_index]
        log.info(f"[GENERATING] {scene['title']}")

        self._speak(f"Now, {scene['title']}!")
        time.sleep(0.5)

        # Generate narration
        narration_text = self.ai.generate_narration(scene["narration_prompt"])

        # Play narration
        log.info("[NARRATING] Playing narration...")
        audio_path = self.ai.speak(narration_text)
        self.audio.play_and_delete(audio_path)

        self.narrated_scenes.add(self.current_scene_index)
        log.info(f"Narration complete. Scenes narrated: {self.narrated_scenes}")

        # Transition to character chat
        time.sleep(0.5)
        self._speak(
            "You can now touch Sippi or Grandfather to talk to them. "
            "Press ready when you want to move to the next page."
        )
        self.state = StoryState.CHAT_WAIT

    def _handle_chat_wait(self):
        """
        Waits for either:
        - A character touch → enter conversation
        - READY button press → advance to next page
        """
        log.info("[CHAT_WAIT] Waiting for character touch or READY...")

        # Valid electrodes for the current page
        current_page = self.current_scene_index
        valid_electrodes = [
            e for e, (pg, _) in MPR121_TOUCH_MAP.items()
            if pg == current_page
        ]
        log.info(f"Valid electrodes for scene {current_page}: {valid_electrodes}")

        # Poll for touch or ready button
        start = time.time()
        while True:
            # Check ready button
            if self.reed.is_ready_pressed():
                time.sleep(0.2)  # debounce
                if self.reed.is_ready_pressed():
                    log.info("READY pressed — advancing to next page.")
                    self._advance_to_next_page()
                    return

            # Check character touch
            touched_list = self.touch.read_touched()
            for electrode in touched_list:
                if electrode in valid_electrodes:
                    page_idx, char_key = MPR121_TOUCH_MAP[electrode]
                    if char_key and char_key in self.characters:
                        log.info(f"Character touched: {char_key} (electrode {electrode})")
                        self._start_character_chat(char_key)
                        return

            time.sleep(0.05)

    def _start_character_chat(self, char_key: str):
        """Greets the character and enters listening mode."""
        character = self.characters[char_key]
        log.info(f"[CHAT] Starting conversation with {character['name']}")

        # Play greeting if first time talking to this character in this scene
        history_key = (self.current_scene_index, char_key)
        if history_key not in self.conversation_history:
            self.conversation_history[history_key] = []
            greeting_path = self.ai.speak(character["greeting"])
            self.audio.play_and_delete(greeting_path)
        else:
            prompt_path = self.ai.speak("I am listening!")
            self.audio.play_and_delete(prompt_path)

        self.state = StoryState.LISTENING
        self._current_char_key = char_key
        self._handle_listening()

    def _handle_listening(self):
        """Records user speech, transcribes, gets character response."""
        char_key = self._current_char_key
        character = self.characters[char_key]
        scene = self.scenes[self.current_scene_index]
        history_key = (self.current_scene_index, char_key)

        log.info(f"[LISTENING] Recording {RECORD_SECONDS}s for {character['name']}...")

        # Record
        audio_path = self.audio.record(duration=RECORD_SECONDS)
        if not audio_path:
            self._speak("Sorry, I could not hear you. Please try again.")
            self.state = StoryState.CHAT_WAIT
            return

        # Transcribe
        user_text = self.ai.transcribe(audio_path)
        os.unlink(audio_path)

        if not user_text:
            self._speak("I did not catch that. Please touch me again and ask your question.")
            self.state = StoryState.CHAT_WAIT
            return

        log.info(f"User said: '{user_text}'")

        # Get character response
        history = self.conversation_history.get(history_key, [])
        response_text = self.ai.get_character_response(
            character=character,
            scene_context=scene["context"],
            user_message=user_text,
            conversation_history=history,
        )

        # Update history
        history.append({"role": "user",  "parts": [user_text]})
        history.append({"role": "model", "parts": [response_text]})
        self.conversation_history[history_key] = history

        # Speak response
        resp_path = self.ai.speak(response_text)
        self.audio.play_and_delete(resp_path)

        self.state = StoryState.CHAT_WAIT

    def _advance_to_next_page(self):
        """
        User pressed READY — read which page is now at the reading position
        and narrate it, or end the story if all 4 scenes are done.
        """
        if len(self.narrated_scenes) >= len(self.scenes):
            self.state = StoryState.STORY_COMPLETE
            return

        # Wait for physical page change — user moves a page tile
        self._speak("Please place the next page and press ready.")
        self.state = StoryState.READY_WAIT

    def _handle_story_complete(self):
        """All scenes narrated — play ending."""
        log.info("[STORY_COMPLETE] All scenes done!")
        ending = (
            "Wonderful! You have heard the whole story of Sippi and the Polythene. "
            "Remember — polythene is harmful to animals and to our earth. "
            "Let us all be like Sippi and take care of our world! Goodbye!"
        )
        self._speak(ending)

    # ─── Helpers ────────────────────────────────────────────────────────────────

    def _get_page_at_reading_position(self) -> str:
        """
        Returns the page code of the page currently at the primary reading slot.
        We use slot "00" (the first reed sensor) as the reading position.
        The page code is determined by WHICH magnet is there — i.e., whichever
        reed sensor is active tells us which coded page tile is placed.
        
        Since each page tile has ONE magnet and is placed in ONE slot at a time,
        we read all active reeds and return the first active one's code.
        In your physical setup: sensor positions are fixed; the page codes are
        the binary labels on the tiles themselves, read by which sensor fires.
        """
        active = self.reed.read_active_pages()
        if not active:
            return None
        # Return the code of the first active slot (primary reading position)
        return active[0]

    def _speak(self, text: str):
        """Helper: generate TTS and play inline."""
        try:
            path = self.ai.speak(text)
            self.audio.play_and_delete(path)
        except Exception as e:
            log.error(f"Speak error: {e}")

    def _play_startup_message(self):
        self._speak(
            "Hello! Welcome to the story of Sippi and the Polythene. "
            "Please arrange your four story pages in any order you like, "
            "then press the ready button to begin!"
        )
