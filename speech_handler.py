import queue
import threading
import numpy as np
import sounddevice as sd
import speech_recognition as sr
import time

class SpeechHandler:
    def __init__(self, text_callback, status_callback=None):
        """
        Initialize the speech-to-text handler using sounddevice.
        
        :param text_callback: Function to call when a phrase is successfully transcribed.
        :param status_callback: Function to call when the recording status changes.
        """
        self.text_callback = text_callback
        self.status_callback = status_callback
        self.recognizer = sr.Recognizer()
        
        # Audio capture settings
        self.sample_rate = 16000
        self.channels = 1
        
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.recording_thread = None
        self.processing_thread = None
        
        # VAD settings
        self.energy_threshold = 400   # Peak amplitude threshold for speaking state
        self.silence_limit = 1.0      # Seconds of silence before finalizing a phrase
        self.max_phrase_limit = 15.0  # Max seconds for a single transcription chunk
        
    def start(self):
        """Start the background recording and transcription threads."""
        if self.is_recording:
            return
            
        self.is_recording = True
        self.audio_queue = queue.Queue()
        
        # Start threads
        self.recording_thread = threading.Thread(target=self._record_loop, daemon=True)
        self.processing_thread = threading.Thread(target=self._process_loop, daemon=True)
        
        self.recording_thread.start()
        self.processing_thread.start()
        
        if self.status_callback:
            self.status_callback("Recording (Waiting for speech)...")
        
    def stop(self):
        """Stop recording and processing."""
        self.is_recording = False
        if self.status_callback:
            self.status_callback("Stopping...")
        
    def _record_loop(self):
        """Callback-driven stream to capture microphone input into a queue."""
        def callback(indata, frames, time_info, status):
            if status:
                print(f"sd.InputStream status: {status}")
            if self.is_recording:
                self.audio_queue.put(indata.copy())
                
        try:
            with sd.InputStream(samplerate=self.sample_rate,
                                channels=self.channels,
                                dtype='int16',
                                callback=callback):
                while self.is_recording:
                    time.sleep(0.1)
        except Exception as e:
            if self.status_callback:
                self.status_callback(f"Microphone Error: {str(e)}")
            self.is_recording = False

    def _process_loop(self):
        """Analyze audio blocks, perform voice activity detection, and slice phrases."""
        phrase_buffer = []
        is_speaking = False
        silence_start = None
        
        while self.is_recording or not self.audio_queue.empty():
            try:
                # Retrieve audio block from queue
                block = self.audio_queue.get(timeout=0.1)
            except queue.Empty:
                if not self.is_recording:
                    break
                
                # Check silence timeout if we were in the middle of a phrase
                if is_speaking and silence_start is not None:
                    if time.time() - silence_start >= self.silence_limit:
                        self._transcribe_phrase(phrase_buffer)
                        phrase_buffer = []
                        is_speaking = False
                        silence_start = None
                        if self.status_callback:
                            self.status_callback("Recording (Waiting for speech)...")
                continue
            
            # Calculate volume metric (maximum amplitude of current chunk)
            energy = np.max(np.abs(block))
            
            if energy >= self.energy_threshold:
                # User is speaking
                if not is_speaking:
                    is_speaking = True
                    if self.status_callback:
                        self.status_callback("Listening...")
                
                silence_start = None
                phrase_buffer.append(block)
                
                # Limit the maximum duration of a single phrase
                samples_accumulated = sum(len(b) for b in phrase_buffer)
                if samples_accumulated >= self.sample_rate * self.max_phrase_limit:
                    self._transcribe_phrase(phrase_buffer)
                    phrase_buffer = []
                    # Keep is_speaking as True, since the volume is still high
            else:
                # Audio is below volume threshold (silence/background noise)
                if is_speaking:
                    phrase_buffer.append(block)
                    if silence_start is None:
                        silence_start = time.time()
                    elif time.time() - silence_start >= self.silence_limit:
                        # Finalize the phrase
                        self._transcribe_phrase(phrase_buffer)
                        phrase_buffer = []
                        is_speaking = False
                        silence_start = None
                        if self.status_callback:
                            self.status_callback("Recording (Waiting for speech)...")
                            
        # Record loop ended; process any leftover audio
        if phrase_buffer:
            self._transcribe_phrase(phrase_buffer)
            
        if self.status_callback:
            self.status_callback("Idle")

    def _transcribe_phrase(self, blocks):
        """Convert list of audio blocks to AudioData and trigger transcription thread."""
        if not blocks:
            return
            
        audio_data = np.concatenate(blocks)
        raw_bytes = audio_data.tobytes()
        
        # Create AudioData object (sample width = 2 bytes for int16)
        sr_audio = sr.AudioData(raw_bytes, self.sample_rate, 2)
        
        # Fire off transcription in a separate daemon thread
        transcribe_thread = threading.Thread(
            target=self._run_transcription, 
            args=(sr_audio,), 
            daemon=True
        )
        transcribe_thread.start()

    def _run_transcription(self, sr_audio):
        """Perform Speech-to-Text call to Google API."""
        try:
            text = self.recognizer.recognize_google(sr_audio)
            text_cleaned = text.strip()
            if text_cleaned:
                self.text_callback(text_cleaned)
        except sr.UnknownValueError:
            # Audio was not recognized (silent breath, background bump)
            pass
        except sr.RequestError as e:
            # Handle connection issues
            self.text_callback(f"[Error: Google STT API request error: {str(e)}]")
