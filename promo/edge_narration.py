"""Regenerate the promo narration with a natural Microsoft Edge neural voice.

Replaces the robotic SAPI "Desktop" voice. Outputs voice{i}.wav (44.1 kHz
stereo 16-bit) so the existing mix/assemble pipeline works unchanged.

Run:  .venv\\Scripts\\python.exe promo\\edge_narration.py [voice]
Default voice: en-US-AriaNeural (warm, natural female).
"""

import asyncio
import os
import subprocess
import sys

import edge_tts

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_promo import NARRATION, AUDIO, FFMPEG

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"


async def gen() -> None:
    os.makedirs(AUDIO, exist_ok=True)
    for i, text in enumerate(NARRATION, start=1):
        mp3 = os.path.join(AUDIO, f"edge{i}.mp3")
        comm = edge_tts.Communicate(text, voice=VOICE, rate="-5%")
        await comm.save(mp3)
        wav = os.path.join(AUDIO, f"voice{i}.wav")
        subprocess.run(
            [FFMPEG, "-y", "-i", mp3, "-ar", "44100", "-ac", "2",
             "-sample_fmt", "s16", wav],
            check=True, capture_output=True,
        )
        print(f"voice{i}: {VOICE} -> {os.path.getsize(wav)//1024} KB")


if __name__ == "__main__":
    asyncio.run(gen())
    print("Neural narration ready.")
