"""Record in the browser and decode each completed take in the kernel."""

import io
from pathlib import Path
import subprocess
import wave

import anywidget
import numpy as np
import traitlets
from IPython.display import display


class LabMic(anywidget.AnyWidget):
    """Notebook recorder. Read get_result() after status becomes 'ready'."""

    _esm = Path(__file__).with_name("recorder.js").read_text(encoding="utf-8")
    _css = Path(__file__).with_name("recorder.css").read_text(encoding="utf-8")
    info = traitlets.Dict().tag(sync=True)

    def __init__(self, sampling_rate=16000, frame_duration_ms=30):
        if not isinstance(sampling_rate, int) or sampling_rate < 1:
            raise ValueError("sampling_rate must be a positive integer")
        if frame_duration_ms <= 0:
            raise ValueError("frame_duration_ms must be positive")
        super().__init__()
        self.sampling_rate = sampling_rate
        self.frame_duration_ms = frame_duration_ms
        self.frame_size = int(sampling_rate * frame_duration_ms / 1000)
        self.bytes_per_sample = 2
        self.bytes_per_frame = self.frame_size * self.bytes_per_sample
        self._take = None
        self._clear("idle", f"Idle · mono at {self.sampling_rate} Hz")
        self.on_msg(self._receive)

    @property
    def status(self):
        return self.info["state"]

    def _clear(self, state, message):
        self.recording_result = None
        self.audio_bytes_io = io.BytesIO()
        self.info = {"state": state, "message": message, "take": self._take}

    def display(self):
        display(self)

    def load_recorder_interface(self, b=None):
        self.display()

    def _receive(self, widget, message, buffers):
        event = message.get("event")
        take = message.get("take")
        if not take:
            return
        if event == "request":
            self._take = take
            self._clear("requesting", "Waiting for microphone permission")
            return
        # A late response from a cancelled or superseded take cannot
        # overwrite the result of a newer attempt.
        if take != self._take or self.status not in ("requesting", "recording"):
            return
        if event == "recording":
            self._clear("recording", "Recording")
        elif event == "error":
            self._clear("error", message.get("message") or "Recording failed. Try again.")
        elif event == "audio":
            try:
                self.load_audio(buffers[0] if len(buffers) == 1 else b"")
            except (ValueError, RuntimeError):
                # load_audio already set a user-visible error on this widget.
                return

    def load_audio(self, encoded):
        """Decode complete audio bytes, including WAV or WebM, without a microphone."""
        self._clear("processing", "Converting audio in Python")
        try:
            if not isinstance(encoded, (bytes, bytearray, memoryview)) or not len(encoded):
                raise ValueError("No audio received. Try a longer recording.")
            result = subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "pipe",
                 "-i", "pipe:0", "-map", "0:a:0", "-ac", "1", "-ar", str(self.sampling_rate),
                 "-f", "s16le", "pipe:1"],
                input=bytes(encoded), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if result.returncode or not result.stdout:
                raise ValueError("FFmpeg could not decode this audio. Try recording again or use a WAV file.")
            samples = np.frombuffer(result.stdout, dtype="<i2").astype(np.int16, copy=True)
            with wave.open(self.audio_bytes_io, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(self.sampling_rate)
                wav.writeframes(result.stdout)
        except OSError as exc:
            message = "Cannot run FFmpeg. Install the ffmpeg executable on the kernel PATH."
            self._clear("error", message)
            raise RuntimeError(message) from exc
        except ValueError as exc:
            self._clear("error", str(exc))
            raise

        self.audio_bytes_io.seek(0)
        self.recording_result = samples
        self.info = {
            "state": "ready", "take": self._take,
            "message": f"Ready · {len(samples)} mono samples at {self.sampling_rate} Hz · "
                       f"{len(samples) / self.sampling_rate:.2f} s",
        }
        return samples

    def get_result(self):
        """Latest completed take as a mono int16 array, or None."""
        return self.recording_result

    get_audio_data = get_result

    def save_to_file(self, path, *, overwrite=False):
        """Save a PCM16 WAV on the kernel machine. Existing files are protected by default."""
        if self.status != "ready" or self.recording_result is None:
            raise RuntimeError("No completed recording. Wait until the widget shows Ready.")
        path = Path(path)
        with path.open("wb" if overwrite else "xb") as output:
            output.write(self.audio_bytes_io.getvalue())
        return path
