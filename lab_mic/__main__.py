"""Check local audio conversion with a one-second generated tone."""

import argparse
import io
import wave

import numpy as np

from . import LabMic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True, help="No microphone or notebook needed")
    parser.add_argument("--rate", type=int, default=16000, help="Output sample rate in Hz")
    args = parser.parse_args()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(8000)
        samples = 8000 * np.sin(2 * np.pi * 440 * np.arange(8000) / 8000)
        stream.writeframes(samples.astype("<i2").tobytes())
    try:
        mic = LabMic(sampling_rate=args.rate)
        mic.load_audio(buf.getvalue())
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(mic.info["message"], mic.get_result().dtype)
    print("Generated tone only. No microphone access or file output.")


if __name__ == "__main__":
    main()
