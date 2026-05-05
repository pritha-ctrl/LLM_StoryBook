# Sippi Story System — Setup Guide

## Hardware Wiring

### Reed Sensors (GPIO, BCM numbering)
Each page tile has a small magnet underneath. The reed sensor closes when the magnet is near.
Wire each reed sensor between its GPIO pin and GND. Internal pull-up is enabled in software.

| Page Code | Page Tile | GPIO Pin | Physical Pin |
|-----------|-----------|----------|--------------|
| 00        | Scene 1   | GPIO 17  | Pin 11       |
| 01        | Scene 2   | GPIO 27  | Pin 13       |
| 10        | Scene 3   | GPIO 22  | Pin 15       |
| 11        | Scene 4   | GPIO 23  | Pin 16       |

### Ready Button
| Function     | GPIO Pin | Physical Pin |
|--------------|----------|--------------|
| Ready button | GPIO 24  | Pin 18       |
| GND          | GND      | Pin 20       |

### MPR121 (I2C Capacitive Touch)
| MPR121 Pin | Pi Pin       |
|------------|--------------|
| VCC        | 3.3V (Pin 1) |
| GND        | GND (Pin 6)  |
| SDA        | GPIO 2 (Pin 3) |
| SCL        | GPIO 3 (Pin 5) |
| ADD        | GND (default address 0x5A) |

### MPR121 Electrode to Character Mapping
| Electrode | Page  | Character   |
|-----------|-------|-------------|
| 0         | Page 1 (Scene 1) | Sippi       |
| 1         | Page 1 (Scene 1) | Grandfather |
| 2         | Page 2 (Scene 2) | Sippi       |
| 3         | Page 2 (Scene 2) | Grandfather |
| 4         | Page 3 (Scene 3) | Sippi       |
| 5         | Page 3 (Scene 3) | Grandfather |
| 6         | Page 4 (Scene 4) | Sippi       |
| 7         | Page 4 (Scene 4) | Grandfather |

Connect conductive pads/foil on each character illustration to the corresponding electrode pin.

### I2C Microphone
Most I2S/I2C mic modules (e.g. ReSpeaker, INMP441) connect via:
- VCC → 3.3V
- GND → GND
- SCK/BCLK → GPIO 18
- WS/LRCLK → GPIO 19
- SD/DOUT → GPIO 20

Enable I2S in `/boot/config.txt`:
```
dtparam=i2s=on
```

### Bluetooth Speaker
Pair your speaker before running:
```bash
bluetoothctl
power on
agent on
scan on
pair XX:XX:XX:XX:XX:XX
connect XX:XX:XX:XX:XX:XX
trust XX:XX:XX:XX:XX:XX
```

Set as default output:
```bash
pactl set-default-sink bluez_sink.XX_XX_XX_XX_XX_XX.a2dp_sink
```

---

## Software Setup

### 1. Enable I2C on the Pi
```bash
sudo raspi-config
# Interface Options → I2C → Enable
```

### 2. Install system dependencies
```bash
sudo apt update
sudo apt install -y python3-pip python3-dev portaudio19-dev mpg123 \
     libasound2-dev ffmpeg i2c-tools
```

### 3. Verify MPR121 is detected
```bash
i2cdetect -y 1
# Should show 5a at address 0x5A
```

### 4. Install Python dependencies
```bash
cd ~/sippi_story
pip3 install -r requirements.txt
```

### 5. Add your Gemini API key
Edit `config.py`:
```python
GEMINI_API_KEY = "your_actual_key_here"
```

Get a free key at: https://aistudio.google.com/app/apikey

### 6. Run the system
```bash
cd ~/sippi_story
python3 main.py
```

---

## How It Works

### Mode 1 — Story Narration
1. User arranges the 4 page tiles in any order on the reading mat
2. User presses the READY button
3. System detects which page is at the primary reading position (reed sensor slot 00)
4. Gemini generates the narration for that scene
5. Edge TTS reads the narration aloud through the Bluetooth speaker
6. System announces that the user can now talk to the characters

### Mode 2 — Character Conversation
1. User touches the Sippi or Grandfather illustration on the current page
2. MPR121 detects which character was touched
3. Character greets the user via TTS
4. System records the user's voice for 5 seconds via the I2C mic
5. faster-whisper transcribes the speech to text
6. Gemini responds in-character (as Sippi or Grandfather, aware of the current scene)
7. Edge TTS speaks the character's response
8. User can keep talking or press READY to go to the next page

### Advancing Pages
- Press READY again after character chat to move to the next page
- Place the next page tile at the reading position
- Press READY to narrate the new scene
- After all 4 scenes are narrated, the story ends with a closing message

---

## Troubleshooting

**No audio output:** Check Bluetooth speaker is paired and set as default sink
```bash
pactl list sinks short
pactl set-default-sink <sink_name>
```

**Mic not recording:** List audio devices
```bash
python3 -c "import pyaudio; p=pyaudio.PyAudio(); [print(i, p.get_device_info_by_index(i)['name']) for i in range(p.get_device_count())]"
```
Set the correct index in `config.py → MIC_DEVICE`

**MPR121 not detected:**
```bash
i2cdetect -y 1
```
Check wiring. If address is not 0x5A, update `MPR121_ADDR` in `sensors.py`

**Reed sensor not triggering:** Test with:
```bash
python3 -c "import RPi.GPIO as GPIO; GPIO.setmode(GPIO.BCM); GPIO.setup(17,GPIO.IN,pull_up_down=GPIO.PUD_UP); print(GPIO.input(17))"
```
Should print 0 when magnet is near, 1 when away.
