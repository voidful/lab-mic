# Lab Mic

[![PyPI version](https://badge.fury.io/py/lab_mic.svg)](https://badge.fury.io/py/lab_mic)

Capture a short recording in a notebook and receive a mono NumPy `int16`
array in Python. Set the target rate on `LabMic`. The default is 16 kHz.

[Package configuration](pyproject.toml) · [Library](lab_mic) · [Recording tests](test_recorder.py)

## Install and check without recording

Install the FFmpeg command-line tool on the **kernel machine**. For example,
use `brew install ffmpeg` on macOS or `sudo apt install ffmpeg` on Ubuntu.
From this checkout in the kernel's Python environment, run

```sh
python -m pip install .
ffmpeg -version
python -m lab_mic --demo
```

The demo converts a generated tone to 16,000 mono samples without asking
for microphone access or writing a file. Try `--demo --rate 22050` to check
a different output rate. To use a file you control, call
`mic.load_audio(path.read_bytes())` with a `pathlib.Path` pointing to a
short WAV or WebM file.

## Record in two notebook cells

Use a trusted notebook with [anywidget](https://anywidget.dev/en/getting-started/)
support. Restart the kernel after installation. The browser needs
[HTTPS or localhost and microphone permission](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).
In the first cell, display the controls.

```python
from lab_mic import LabMic

mic = LabMic(sampling_rate=16000)
mic.display()
```

1. Select **Start recording** and allow access. Merely displaying the
   controls does not request microphone permission.
2. Speak, then select **Stop recording**. Wait for **Ready** with the
   sample count, rate and duration. The preview plays the browser's
   original clip. The kernel converts it to mono PCM16 with FFmpeg.
3. Run the second cell **after** conversion.

```python
audio = mic.get_result()
if audio is None:
    print(mic.status, mic.info["message"])
else:
    print(audio.shape, audio.dtype, len(audio) / mic.sampling_rate)
    print(mic.save_to_file("take-01.wav"))
```

`get_result()` and `get_audio_data()` return the same array. During a
request, recording, conversion or error they return `None`. Starting another
take clears the previous result. Save or copy it first. An existing path
raises `FileExistsError` unless you explicitly pass `overwrite=True`.

## Recording and recovery

* **Permission denied** — check the browser's site permissions and try
  again. Cancel a pending request with **Cancel**.
* **No controls** — verify that the notebook frontend can render widgets
  and the kernel uses the environment where you installed this checkout.
* **Conversion error** — check `ffmpeg -version` from the kernel and run the
  tone demo. Press **Try again** to make a new recording.
* **Remote notebooks** — stopping a recording sends the encoded clip to
  the connected Python kernel. Saving writes to the kernel's filesystem.
  Use a kernel you trust and keep recordings short. The widget holds the
  clip in memory and uses binary messages rather than a text input.

Tested with JupyterLab 4, ipywidgets 8 and Chrome using a synthetic audio
stream. A physical microphone and hosted notebook services may behave
differently. `python -m unittest -v test_recorder` runs without a microphone.

## License

This project is licensed under the MIT License.
