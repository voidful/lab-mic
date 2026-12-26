import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from lab_mic import LabMic


def clip():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setnchannels(2)
        stream.setsampwidth(2)
        stream.setframerate(8000)
        stream.writeframes(np.full((8000, 2), 400, dtype="<i2").tobytes())
    return buf.getvalue()


class RecorderTest(unittest.TestCase):
    def test_permission_and_late_messages(self):
        mic = LabMic()
        mic._receive(mic, dict(event="request", take="one"), [])
        mic._receive(mic, dict(event="error", take="one", message="Denied"), [])
        self.assertEqual(mic.status, "error")
        mic._receive(mic, dict(event="request", take="two"), [])
        mic._receive(mic, dict(event="audio", take="one"), [clip()])
        self.assertEqual(mic.status, "requesting")
        self.assertIsNone(mic.get_result())
        mic._receive(mic, dict(event="audio", take="two"), [])
        self.assertEqual(mic.status, "error")

    def test_missing_ffmpeg(self):
        mic = LabMic()
        with patch("subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError, "FFmpeg"):
                mic.load_audio(clip())
        self.assertEqual(mic.status, "error")
        self.assertIsNone(mic.get_audio_data())

    @unittest.skipUnless(shutil.which("ffmpeg"), "Requires FFmpeg")
    def test_multiple_widgets_and_retry(self):
        mic, other = LabMic(), LabMic()
        mic._receive(mic, dict(event="request", take="one"), [])
        mic._receive(mic, dict(event="audio", take="one"), [memoryview(clip())])
        self.assertEqual(mic.status, "ready")
        self.assertIsNone(other.get_result())
        self.assertEqual(mic.get_result().shape, (16000,))
        self.assertEqual(mic.get_result().dtype, np.int16)
        mic._receive(mic, dict(event="request", take="two"), [])
        self.assertIsNone(mic.get_result())
        mic._receive(mic, dict(event="audio", take="two"), [b"bad"])
        self.assertEqual(mic.status, "error")
        self.assertIsNone(mic.get_result())
        mic.load_audio(clip())
        self.assertEqual(mic.status, "ready")

    @unittest.skipUnless(shutil.which("ffmpeg"), "Requires FFmpeg")
    def test_save_protects_existing_file(self):
        mic = LabMic(sampling_rate=22050)
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "take.wav"
            with self.assertRaises(RuntimeError):
                mic.save_to_file(dest)
            mic.load_audio(clip())
            mic.save_to_file(dest)
            with wave.open(str(dest)) as stream:
                self.assertEqual(stream.getframerate(), 22050)
                self.assertEqual(stream.getnframes(), 22050)
                self.assertEqual(stream.getnchannels(), 1)
                self.assertEqual(stream.getsampwidth(), 2)
            with self.assertRaises(FileExistsError):
                mic.save_to_file(dest)
