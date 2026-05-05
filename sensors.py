"""
sensors.py — Reed sensor (GPIO) and MPR121 (I2C capacitive touch) management
"""

import time
import logging
import RPi.GPIO as GPIO

log = logging.getLogger(__name__)

# MPR121 I2C address (default 0x5A, can be 0x5B/5C/5D with address pins)
MPR121_ADDR = 0x5A


class ReedSensorManager:
    """
    Manages 4 reed sensors on GPIO pins.
    Each reed sensor corresponds to a page code slot.
    Reed is active LOW (closes to GND when magnet present).
    Also manages the READY button.
    """

    def __init__(self, reed_pins: dict):
        """
        reed_pins: dict mapping page_code -> GPIO BCM pin
        e.g. {"00": 17, "01": 27, "10": 22, "11": 23}
        """
        self.reed_pins = reed_pins
        self._setup_gpio()

    def _setup_gpio(self):
        from config import READY_BUTTON_PIN
        self.ready_pin = READY_BUTTON_PIN

        for code, pin in self.reed_pins.items():
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            log.info(f"Reed sensor for page {code} on GPIO {pin}")

        GPIO.setup(self.ready_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        log.info(f"Ready button on GPIO {self.ready_pin}")

    def read_active_pages(self) -> list:
        """
        Returns list of page codes whose reed sensors are currently closed (magnet present).
        Active LOW — GPIO.LOW means magnet is present.
        """
        active = []
        for code, pin in self.reed_pins.items():
            if GPIO.input(pin) == GPIO.LOW:
                active.append(code)
        return active

    def get_page_at_slot(self, slot_code: str) -> bool:
        """Returns True if a magnet (page) is present at the given slot."""
        pin = self.reed_pins.get(slot_code)
        if pin is None:
            return False
        return GPIO.input(pin) == GPIO.LOW

    def is_ready_pressed(self) -> bool:
        """Returns True if ready button is currently pressed (active LOW)."""
        return GPIO.input(self.ready_pin) == GPIO.LOW

    def wait_for_ready(self, debounce_ms: int = 200):
        """Blocks until the ready button is pressed and released."""
        log.info("Waiting for READY button press...")
        # Wait for press
        while GPIO.input(self.ready_pin) == GPIO.HIGH:
            time.sleep(0.05)
        time.sleep(debounce_ms / 1000)
        # Wait for release
        while GPIO.input(self.ready_pin) == GPIO.LOW:
            time.sleep(0.05)
        log.info("READY button pressed.")

    def get_current_page_sequence(self) -> list:
        """
        Reads all 4 reed sensors and returns the ordered list of active page codes.
        Returns list of page codes in slot order (slot 00, 01, 10, 11).
        """
        sequence = []
        for code in ["00", "01", "10", "11"]:
            if self.get_page_at_slot(code):
                sequence.append(code)
        return sequence


class MPR121Manager:
    """
    Manages MPR121 capacitive touch sensor over I2C.
    Electrodes 0-7 map to the 8 story characters (2 per page).
    """

    def __init__(self, address: int = MPR121_ADDR):
        self.address = address
        self._bus = None
        self._setup()

    def _setup(self):
        try:
            import smbus2
            self._bus = smbus2.SMBus(1)  # I2C bus 1 on Pi
            self._init_mpr121()
            log.info(f"MPR121 initialized at I2C address 0x{self.address:02X}")
        except Exception as e:
            log.error(f"MPR121 init failed: {e}")
            self._bus = None

    def _init_mpr121(self):
        """Configure MPR121 registers for reliable touch detection."""
        bus = self._bus
        addr = self.address

        # Soft reset
        bus.write_byte_data(addr, 0x80, 0x63)
        time.sleep(0.01)

        # Set touch/release thresholds for all 12 electrodes
        for i in range(12):
            bus.write_byte_data(addr, 0x41 + i * 2, 12)   # Touch threshold
            bus.write_byte_data(addr, 0x42 + i * 2, 6)    # Release threshold

        # Baseline filtering
        bus.write_byte_data(addr, 0x2B, 0x01)  # Max half delta rising
        bus.write_byte_data(addr, 0x2C, 0x01)  # Noise half delta amount rising
        bus.write_byte_data(addr, 0x2D, 0x0E)  # Max half delta falling
        bus.write_byte_data(addr, 0x2E, 0x00)  # Noise half delta amount falling
        bus.write_byte_data(addr, 0x2F, 0x01)  # Noise count limit rising
        bus.write_byte_data(addr, 0x30, 0xFF)  # Delay limit rising
        bus.write_byte_data(addr, 0x31, 0x04)  # Filter delay count limit falling

        # Charge/discharge current and time
        bus.write_byte_data(addr, 0x5C, 0x10)
        bus.write_byte_data(addr, 0x5D, 0x20)

        # Enable 8 electrodes (ECR register) — electrodes 0-7
        # CDT=16us, SFI=4, ESI=16ms → FFI=6 (0b110 << 6 = 0xC0), CDT=1 (001), ESI=001
        bus.write_byte_data(addr, 0x5E, 0x88)  # Enable electrodes 0-7

    def read_touched(self) -> list:
        """
        Returns list of electrode indices that are currently touched.
        Only returns indices 0-7 (the 8 character electrodes).
        """
        if self._bus is None:
            return []
        try:
            # Touch status is 2 bytes at register 0x00
            lsb = self._bus.read_byte_data(self.address, 0x00)
            msb = self._bus.read_byte_data(self.address, 0x01)
            touched_bits = ((msb & 0x0F) << 8) | lsb
            touched = []
            for i in range(8):  # Only check electrodes 0-7
                if touched_bits & (1 << i):
                    touched.append(i)
            return touched
        except Exception as e:
            log.warning(f"MPR121 read error: {e}")
            return []

    def wait_for_touch(self, valid_electrodes: list = None, timeout: float = 30.0) -> int:
        """
        Blocks until one of the valid_electrodes is touched.
        Returns the touched electrode index, or -1 on timeout.
        valid_electrodes: list of electrode indices to accept (None = accept any 0-7)
        """
        if valid_electrodes is None:
            valid_electrodes = list(range(8))

        start = time.time()
        last_touched = []

        while time.time() - start < timeout:
            current = self.read_touched()
            # Detect new touches (not held)
            new_touches = [e for e in current if e not in last_touched]
            for electrode in new_touches:
                if electrode in valid_electrodes:
                    log.info(f"Touch detected on electrode {electrode}")
                    return electrode
            last_touched = current
            time.sleep(0.05)

        log.info("Touch wait timed out.")
        return -1

    def get_character_from_touch(self, electrode: int, touch_map: dict) -> tuple:
        """
        Maps electrode index to (page_index, character_key) using touch_map.
        Returns (None, None) if not found.
        """
        return touch_map.get(electrode, (None, None))
