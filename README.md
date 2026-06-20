# AI Voice Notes & Meeting Assistant

A premium, modern desktop application built in Python that captures microphone input, transcribes conversations in real time, organizes them with accurate timestamps, and generates structured, AI-powered meeting summaries, action items, and decision logs using the Google Gemini API.

Built with a sleek, dark-themed **Superhero** interface, the application runs entirely asynchronously using thread-safe event pipelines to prevent GUI freezes during audio stream captures and API requests.

---

## Key Features

- **Live Speech Recognition**: High-accuracy, continuous speech-to-text transcription powered by Google Web Speech API.
- **Microphone Fallback & Compatibility**: Shifted audio backend from legacy `PyAudio` to `sounddevice` and `soundfile` to enable native Windows support without requiring C++ compilation tools.
- **Dynamic Energy VAD (Voice Activity Detection)**: Automatically pauses transcription and segments sentences when silence is detected, preventing continuous idle queries to STT endpoints.
- **AI Summary Generator**: Instantly formats transcript sessions into structured summaries, key discussion points, explicit action items (Who does What by When), and final decisions.
- **Secure Key Settings**: Configurable Google Gemini API Key input directly through the visual application, with toggleable masking (`*` formatting) and automated local persistence via `.env`.
- **Export System**: Export full transcripts with formatting and timestamps to text files locally.

---

## Technology Stack

- **Core**: Python 3.10+ (Fully compatible with Python 3.14+)
- **Interface**: `Tkinter` with `ttkbootstrap` (Superhero Theme)
- **Audio Capture**: `sounddevice` & `numpy`
- **Speech Engine**: `SpeechRecognition`
- **AI Model**: Google Gemini API via official modern SDK (`google-genai`)
- **Config Store**: `python-dotenv`

---

## Directory Structure

```text
STT-internship/
│
├── app.py                # Main GUI application & interface controllers
├── speech_handler.py     # Background audio capture & VAD-based transcription
├── summarizer.py         # Gemini API client wrapper for structured summaries
├── config.py             # Config manager loading/writing settings to .env
│
├── transcripts/          # Output directory for exported .txt transcripts
│   └── transcript_*.txt  # Saved transcripts
│
├── venv/                 # Isolated Python virtual environment
├── .env                  # Locally generated storage for GEMINI_API_KEY
├── .gitignore            # Git ignore configurations
├── requirements.txt      # List of pip package dependencies
└── README.md             # Developer & User Documentation
```

---

## Getting Started

### 1. Prerequisites
Make sure Python is installed on your system (Python 3.10 or higher is recommended).

### 2. Setup Virtual Environment & Install
Navigate to the project directory, initialize/activate the virtual environment, and install requirements:

```bash
# 1. Create the virtual environment
python -m venv venv

# 2. Activate the virtual environment
# On Windows (PowerShell):
.\venv\Scripts\activate
# On Windows (Command Prompt):
.\venv\Scripts\activate.bat
# On Linux/macOS:
source venv/bin/activate

# 3. Install requirements
pip install -r requirements.txt
```

### 3. Google Gemini API Key
To use the AI Summarization feature, you need a Google Gemini API Key. You can get one for free from the [Google AI Studio](https://aistudio.google.com/).

### 4. Running the Application
Ensure your virtual environment is active, then run:

```bash
python app.py
```

Upon launching:
1. Click the **Settings** button in the top right.
2. Enter your **Google Gemini API Key** and click **Save Settings**.
3. Click **Start Recording** and speak into your microphone.
4. Watch the live transcript update with timestamps in real time.
5. Click **Stop Recording** when finished.
6. Click **Generate AI Summary** to receive structured meeting notes.
7. Click **Save Transcript** to export your text file records.

---

## Developer Implementation Notes

- **Avoiding Legacy PyAudio Blocker**: PyAudio relies on compiling C++ code against `portaudio` on the local machine during setup, which frequently fails on modern Python environments and Windows without installing heavy build toolchains. By capturing raw audio via `sounddevice` into a NumPy array, converting to 16-bit PCM bytes (`indata.tobytes()`), and feeding it to `speech_recognition.AudioData`, we bypass PyAudio entirely while maintaining high audio fidelity.
- **Thread Safety**: All networking (Gemini API calls) and CPU-bound blocking (waiting for Speech-to-Text API responses) are delegated to background daemon threads. To keep the GUI stable, a thread-safe `queue.Queue` handles message-passing back to Tkinter, which regularly polls for updates using `root.after()`.
- **Dynamic Indicators**: The status lights on the top-right transition gracefully:
  - **Grey**: Application is idle.
  - **Green**: Recording stream is listening.
  - **Red**: Sound is actively being processed into the transcript queue.
