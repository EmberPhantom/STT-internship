import tkinter as tk
from tkinter import messagebox
from tkinter import filedialog
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.widgets.scrolled import ScrolledText
import queue
import time
from datetime import datetime
from pathlib import Path

# Local imports
import config
from speech_handler import SpeechHandler
from summarizer import Summarizer

class VoiceNotesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Voice Notes & Meeting Assistant")
        self.root.geometry("1000x700")
        self.root.minsize(800, 600)
        
        # State variables
        self.is_recording = False
        self.transcript_lines = []  # List of tuples: (timestamp_str, text_str)
        self.transcription_queue = queue.Queue()
        self.status_queue = queue.Queue()
        
        # Initialize backend modules
        self.summarizer = Summarizer()
        # Initialize speech handler with thread-safe queues
        self.speech_handler = SpeechHandler(
            text_callback=self._queue_text,
            status_callback=self._queue_status
        )
        
        # Setup UI
        self.setup_ui()
        
        # Start periodic GUI queue poller (runs every 100ms)
        self.root.after(100, self.poll_queues)
        
        # Display greeting/API warning if not configured
        self.check_api_key_status()

    def check_api_key_status(self):
        """Check if Gemini API Key is configured, notify user if not."""
        api_key = config.get_api_key()
        if not api_key:
            self.update_status_bar("Warning: Google Gemini API Key is missing. Click 'Settings' to add one.")
            self.transcript_widget.insert(
                END, 
                "[System Notice] Please click 'Settings' to configure your Google Gemini API Key "
                "to enable the AI Summarizer.\n\n",
                "system"
            )
            self.transcript_widget.see(END)

    def setup_ui(self):
        # Configure overall grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # Main Container Frame
        main_container = tb.Frame(self.root, padding=20)
        main_container.grid(row=0, column=0, sticky="nsew")
        main_container.columnconfigure(0, weight=1)
        main_container.rowconfigure(2, weight=1)  # the content areas take up available vertical space
        
        # ==========================================
        # 1. TOP HEADER SECTION
        # ==========================================
        header_frame = tb.Frame(main_container)
        header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 15))
        header_frame.columnconfigure(0, weight=1)
        
        # Title Label
        title_label = tb.Label(
            header_frame, 
            text="AI Voice Notes & Meeting Assistant", 
            font=("Outfit", 20, "bold"),
            bootstyle="primary"
        )
        title_label.grid(row=0, column=0, sticky="w")
        
        # Status Area (Indicator light + text)
        status_container = tb.Frame(header_frame)
        status_container.grid(row=0, column=1, sticky="e")
        
        # Dynamic Light Canvas (Glowing dot indicator)
        bg_color = tb.Style().lookup('TFrame', 'background')
        self.status_canvas = tk.Canvas(status_container, width=20, height=20, highlightthickness=0, bg=bg_color)
        self.status_canvas.grid(row=0, column=0, padx=(0, 8))
        self.status_circle = self.status_canvas.create_oval(3, 3, 17, 17, fill="grey50", outline="")
        
        # Status Label
        self.status_lbl = tb.Label(
            status_container, 
            text="Idle", 
            font=("Outfit", 12, "bold"),
            bootstyle="secondary"
        )
        self.status_lbl.grid(row=0, column=1, sticky="w")
        
        # ==========================================
        # 2. CONTROLS PANEL (BUTTONS ROW)
        # ==========================================
        controls_frame = tb.Frame(main_container, padding=(0, 5, 0, 15))
        controls_frame.grid(row=1, column=0, sticky="ew")
        
        # Start button
        self.btn_start = tb.Button(
            controls_frame, 
            text="▶  Start Recording", 
            bootstyle="success", 
            padding=(15, 8),
            command=self.start_recording
        )
        self.btn_start.grid(row=0, column=0, padx=(0, 10))
        
        # Stop button
        self.btn_stop = tb.Button(
            controls_frame, 
            text="■  Stop Recording", 
            bootstyle="danger", 
            padding=(15, 8),
            command=self.stop_recording
        )
        self.btn_stop.grid(row=0, column=1, padx=(0, 10))
        self.btn_stop.configure(state=DISABLED)  # disabled initially
        
        # Generate summary button
        self.btn_summary = tb.Button(
            controls_frame, 
            text="🪄  Generate AI Summary", 
            bootstyle="warning", 
            padding=(15, 8),
            command=self.generate_summary
        )
        self.btn_summary.grid(row=0, column=2, padx=(0, 10))
        
        # Save transcript button
        self.btn_save = tb.Button(
            controls_frame, 
            text="💾  Save Transcript", 
            bootstyle="info", 
            padding=(15, 8),
            command=self.save_transcript
        )
        self.btn_save.grid(row=0, column=3, padx=(0, 10))
        
        # Settings button (aligned to the right)
        controls_frame.columnconfigure(4, weight=1)  # Spacer column
        
        self.btn_settings = tb.Button(
            controls_frame, 
            text="⚙  Settings", 
            bootstyle="secondary-outline", 
            padding=(15, 8),
            command=self.open_settings
        )
        self.btn_settings.grid(row=0, column=5, sticky="e")
        
        # ==========================================
        # 3. CONTENT AREA (PANES)
        # ==========================================
        panes_frame = tb.Frame(main_container)
        panes_frame.grid(row=2, column=0, sticky="nsew")
        panes_frame.columnconfigure(0, weight=1)
        panes_frame.columnconfigure(1, weight=1)
        panes_frame.rowconfigure(0, weight=1)
        
        # --- LEFT PANE: LIVE TRANSCRIPT ---
        transcript_container = tb.LabelFrame(
            panes_frame, 
            text=" Live Transcript "
        )
        transcript_container.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        transcript_container.columnconfigure(0, weight=1)
        transcript_container.rowconfigure(0, weight=1)
        
        self.transcript_widget = ScrolledText(
            transcript_container,
            wrap=WORD,
            font=("Consolas", 11),
            autohide=True
        )
        self.transcript_widget.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        # Configure text tags for pretty formatting
        self.transcript_widget.tag_configure("timestamp", foreground="#00bc8c") # Teal/Green
        self.transcript_widget.tag_configure("text", foreground="#f8f9fa")      # Light white
        self.transcript_widget.tag_configure("system", foreground="#f39c12")    # Amber
        
        # --- RIGHT PANE: AI SUMMARY ---
        summary_container = tb.LabelFrame(
            panes_frame, 
            text=" AI Summary & Meeting Assistant "
        )
        summary_container.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        summary_container.columnconfigure(0, weight=1)
        summary_container.rowconfigure(0, weight=1)
        
        self.summary_widget = ScrolledText(
            summary_container,
            wrap=WORD,
            font=("Helvetica", 11),
            autohide=True
        )
        self.summary_widget.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.summary_widget.insert(
            END, 
            "The AI summary will appear here after you record some audio and click 'Generate AI Summary'."
        )
        
        # ==========================================
        # 4. BOTTOM STATUS BAR
        # ==========================================
        self.status_bar = tb.Label(
            main_container, 
            text="Ready.", 
            font=("Outfit", 10),
            bootstyle="secondary",
            anchor="w",
            padding=(5, 5, 5, 0)
        )
        self.status_bar.grid(row=3, column=0, sticky="ew", pady=(10, 0))

    # ==========================================
    # ACTION CONTROLLERS & WORKERS
    # ==========================================
    def update_status_bar(self, text):
        """Update status bar text."""
        self.status_bar.configure(text=text)

    def set_gui_recording_state(self, is_rec):
        """Configure button states and dot colors depending on recording active."""
        self.is_recording = is_rec
        if is_rec:
            # Change indicator dot to green
            self.status_canvas.itemconfig(self.status_circle, fill="#00bc8c")
            self.status_lbl.configure(text="Recording", bootstyle="success")
            
            # Button states
            self.btn_start.configure(state=DISABLED)
            self.btn_stop.configure(state=NORMAL)
            self.btn_summary.configure(state=DISABLED)
            self.btn_save.configure(state=DISABLED)
            self.btn_settings.configure(state=DISABLED)
        else:
            # Change indicator dot to grey/orange based on stopping status
            self.status_canvas.itemconfig(self.status_circle, fill="grey50")
            self.status_lbl.configure(text="Idle", bootstyle="secondary")
            
            # Button states
            self.btn_start.configure(state=NORMAL)
            self.btn_stop.configure(state=DISABLED)
            self.btn_summary.configure(state=NORMAL)
            self.btn_save.configure(state=NORMAL)
            self.btn_settings.configure(state=NORMAL)

    def start_recording(self):
        """Initiate speech capture."""
        self.set_gui_recording_state(True)
        self.speech_handler.start()
        self.update_status_bar("Microphone stream active. Listening...")

    def stop_recording(self):
        """Halt speech capture."""
        self.update_status_bar("Stopping recording... processing buffer...")
        self.speech_handler.stop()
        # Note: self.set_gui_recording_state(False) will be triggered when the 
        # speech handler processing loop finishes and reports "Idle" status.

    def generate_summary(self):
        """Trigger Gemini API to generate the meeting assistant notes."""
        # Get current transcript text
        transcript_text = ""
        for ts, txt in self.transcript_lines:
            transcript_text += f"[{ts}] {txt}\n"
            
        if not transcript_text.strip():
            messagebox.showwarning("Empty Transcript", "There is no transcription available to summarize. Please record some speech first!")
            return
            
        self.summary_widget.delete("1.0", END)
        self.summary_widget.insert(END, "Connecting to Gemini API and generating structured summary...\n")
        self.update_status_bar("Summarizing transcript...")
        
        # Run api call in a background thread to prevent UI freezing
        import threading
        def worker():
            res = self.summarizer.generate_summary(transcript_text)
            self.root.after(0, lambda: self.show_summary(res))
            
        threading.Thread(target=worker, daemon=True).start()

    def show_summary(self, summary_text):
        """Render generated summary on main thread."""
        self.summary_widget.delete("1.0", END)
        self.summary_widget.insert(END, summary_text)
        self.update_status_bar("Summary generated successfully.")

    def save_transcript(self):
        """Export transcription record to file."""
        if not self.transcript_lines:
            messagebox.showwarning("Empty Transcript", "Nothing to save yet.")
            return
            
        # Get filename recommendation
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"transcript_{timestamp}.txt"
        
        # Open dialog
        save_path = filedialog.asksaveasfilename(
            initialdir=str(config.TRANSCRIPTS_DIR),
            initialfile=default_filename,
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")]
        )
        
        if not save_path:
            return
            
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write("=== AI VOICE NOTES TRANSCRIPT ===\n")
                f.write(f"Generated On: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=================================\n\n")
                for ts, txt in self.transcript_lines:
                    f.write(f"[{ts}] {txt}\n")
            
            self.update_status_bar(f"Saved successfully to: {Path(save_path).name}")
            messagebox.showinfo("Success", f"Transcript saved successfully to:\n{save_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save file:\n{str(e)}")

    def open_settings(self):
        """Open settings dialog for Gemini API Key input."""
        settings_win = tb.Toplevel(self.root)
        settings_win.title("Settings")
        settings_win.geometry("500x250")
        settings_win.resizable(False, False)
        settings_win.transient(self.root)  # Keep on top of main window
        settings_win.grab_set()  # Modal window
        
        # Center the window
        settings_win.update_idletasks()
        width = settings_win.winfo_width()
        height = settings_win.winfo_height()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (width // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (height // 2)
        settings_win.geometry(f"{width}x{height}+{x}+{y}")
        
        container = tb.Frame(settings_win, padding=20)
        container.pack(fill=BOTH, expand=YES)
        
        # Header
        lbl_header = tb.Label(
            container, 
            text="Settings Manager", 
            font=("Outfit", 14, "bold"),
            bootstyle="primary"
        )
        lbl_header.pack(anchor="w", pady=(0, 15))
        
        # Key Label
        lbl_key = tb.Label(
            container, 
            text="Google Gemini API Key:", 
            font=("Outfit", 10, "bold")
        )
        lbl_key.pack(anchor="w", pady=(0, 5))
        
        # Key Entry (masked by default)
        key_var = tk.StringVar(value=config.get_api_key())
        entry_key = tb.Entry(
            container, 
            textvariable=key_var, 
            show="*",
            width=50
        )
        entry_key.pack(fill=X, pady=(0, 5))
        
        # Show/Hide Checkbutton
        show_var = tk.BooleanVar(value=False)
        def toggle_show():
            if show_var.get():
                entry_key.configure(show="")
            else:
                entry_key.configure(show="*")
                
        chk_show = tb.Checkbutton(
            container, 
            text="Show API Key", 
            variable=show_var,
            command=toggle_show,
            bootstyle="primary-round-toggle"
        )
        chk_show.pack(anchor="w", pady=(0, 20))
        
        # Buttons Frame
        btn_frame = tb.Frame(container)
        btn_frame.pack(fill=X, side=BOTTOM)
        
        def save():
            new_key = key_var.get().strip()
            config.save_api_key(new_key)
            settings_win.destroy()
            if new_key:
                self.update_status_bar("API Key updated.")
                messagebox.showinfo("Success", "Gemini API key updated successfully.")
            else:
                self.update_status_bar("Warning: API Key removed.")
                
        btn_save = tb.Button(
            btn_frame, 
            text="Save Settings", 
            bootstyle="success", 
            command=save
        )
        btn_save.pack(side=RIGHT, padx=5)
        
        btn_cancel = tb.Button(
            btn_frame, 
            text="Cancel", 
            bootstyle="secondary", 
            command=settings_win.destroy
        )
        btn_cancel.pack(side=RIGHT, padx=5)

    # ==========================================
    # THREAD-SAFE QUEUE HANDLERS
    # ==========================================
    def _queue_text(self, text):
        """Called by background SpeechHandler when transcription completes."""
        self.transcription_queue.put(text)

    def _queue_status(self, status):
        """Called by background SpeechHandler when state changes."""
        self.status_queue.put(status)

    def poll_queues(self):
        """Periodically check status and transcription queues on the main thread."""
        # 1. Process Transcription queue
        while not self.transcription_queue.empty():
            try:
                text = self.transcription_queue.get_nowait()
                # Create timestamp
                timestamp_str = datetime.now().strftime("%H:%M:%S")
                
                # Store line in list
                self.transcript_lines.append((timestamp_str, text))
                
                # Display in ScrolledText
                self.transcript_widget.insert(END, f"[{timestamp_str}] ", "timestamp")
                self.transcript_widget.insert(END, f"{text}\n\n", "text")
                self.transcript_widget.see(END)
                
                # Update bottom status with short snippet of transcript
                self.update_status_bar(f"Transcribed: \"{text[:40]}...\"")
            except queue.Empty:
                break
                
        # 2. Process Status queue
        while not self.status_queue.empty():
            try:
                status = self.status_queue.get_nowait()
                self.update_status_bar(status)
                
                # Check status and update UI accordingly
                if status.startswith("Recording"):
                    self.set_gui_recording_state(True)
                elif status == "Listening...":
                    self.set_gui_recording_state(True)
                    self.status_canvas.itemconfig(self.status_circle, fill="#e74c3c") # Red glowing dot for active voice capture
                    self.status_lbl.configure(text="Listening...", bootstyle="danger")
                elif status == "Idle" or status == "Stopped":
                    self.set_gui_recording_state(False)
                elif status.startswith("Error") or status.startswith("Microphone Error"):
                    self.set_gui_recording_state(False)
                    self.status_canvas.itemconfig(self.status_circle, fill="grey50")
                    messagebox.showerror("Audio Stream Error", status)
            except queue.Empty:
                break
                
        # Schedule next poll in 100ms
        self.root.after(100, self.poll_queues)

if __name__ == "__main__":
    # Create the root window with Superhero dark theme
    root = tb.Window(themename="superhero")
    app = VoiceNotesApp(root)
    root.mainloop()
