"""Build the JUDGE video (2+ min) from real screenshots, per the approved script.

15 shots, English narration (Aria neural), quiet music, crossfades.
Run:  .venv\\Scripts\\python.exe promo\\build_judge_video.py
Output: promo/lifepath_judge.mp4
"""

import array
import asyncio
import math
import os
import subprocess
import sys
import wave

import edge_tts

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(HERE, "frames2")
AUDIO = os.path.join(HERE, "audio_judge")
FFMPEG = os.environ.get(
    "FFMPEG_BIN",
    r"C:\Users\Admin\AppData\Local\Temp\opencode\ffmpeg\extracted\ffmpeg-7.1-essentials_build\bin\ffmpeg.exe",
)
os.makedirs(AUDIO, exist_ok=True)

SR = 44100
FADE = 0.5
LEAD = 0.5
TAIL = 1.0
MUSIC_GAIN = 0.10
VOICE_GAIN = 0.95
VOICE = "en-US-AriaNeural"
RATE = "-8%"

SLIDES = [
    "01_intro.png", "02_register.png", "03_upload.png", "04_table.png", "05_chart.png",
    "06_slider.png", "07_stress.png", "08_saved.png", "09_failure.png", "10_r2.png",
    "11_a2.png", "12_a3.png", "13_a4.png", "14_v2.png", "15_outro.png",
]

NARRATION = [
    "When you're fifteen, saving for a dream is hard — pocket money just disappears. LifePath is a savings planner built for teenagers.",
    "Sign up with just a nickname and a password. No email, no phone, no real name — and your password is stored only as a secure hash.",
    "Snap a screenshot of the thing you want, plus a receipt, and press Analyze.",
    "Our AI — Qwen on Groq — reads the price, your income and spending, and tags exactly where every number came from. Edit any cell in one click.",
    "This is Plan A, your current pace, and Plan B with your changes. Two curves, one goal line — and the layout never jumps.",
    "Move the sliders to build Plan B, and see how many weeks faster you'll get there.",
    "Then stress-test a surprise expense on any week you choose — a cash gap is flagged instantly.",
    "Save your plan, and it's waiting for you next time. Refresh — it's still there.",
    "And if the input is bad — like a cat instead of a product — you get a clear hint, and your plan is never lost.",
    "It's all proven for the judges: four calculator tests — two simple cases, a repeat, and a complex fifty-two-week plan.",
    "Ten out of ten correct, versus three for a raw LLM.",
    "Accuracy checked across twenty examples, with honest limitations.",
    "And real AI bugs that we caught with tests and fixed.",
    "Unlike tools that need manual entry or your bank account, LifePath just reads a screenshot.",
    "LifePath. Dream it. Plan it. Get it.",
]


def wav_duration(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


def read_wav_mono(path):
    with wave.open(path, "rb") as w:
        n, ch = w.getnframes(), w.getnchannels()
        raw = w.readframes(n)
    s = array.array("h"); s.frombytes(raw)
    if sys.byteorder == "big":
        s.byteswap()
    if ch == 2:
        return array.array("f", ((s[i] + s[i+1]) / 2 / 32768.0 for i in range(0, len(s), 2)))
    return array.array("f", (x / 32768.0 for x in s))


async def gen_voices():
    for i, text in enumerate(NARRATION, 1):
        mp3 = os.path.join(AUDIO, f"j{i}.mp3")
        await edge_tts.Communicate(text, voice=VOICE, rate=RATE).save(mp3)
        wav = os.path.join(AUDIO, f"voice{i}.wav")
        subprocess.run([FFMPEG, "-y", "-i", mp3, "-ar", "44100", "-ac", "2",
                        "-sample_fmt", "s16", wav], check=True, capture_output=True)
        print(f"voice{i}: {wav_duration(wav):.2f}s")


def synth_music(total):
    n = int(total * SR)
    chords = [[261.63, 329.63, 392.00], [196.00, 246.94, 293.66],
              [220.00, 261.63, 329.63], [174.61, 220.00, 261.63]]
    cl = 8.0
    buf = array.array("f", [0.0]) * n
    for start in [i * cl for i in range(int(math.ceil(total / cl)))]:
        chord = chords[int(start / cl) % 4]
        s0 = int(start * SR); s1 = min(n, int((start + cl + 1.0) * SR)); seg = s1 - s0
        for k in range(seg):
            t = k / SR
            env = max(0.0, min(1.0, t / 1.5) * min(1.0, (seg / SR - t) / 1.5))
            val = sum(math.sin(2 * math.pi * f * t) + 0.4 * math.sin(2 * math.pi * (f / 2) * t) for f in chord)
            buf[s0 + k] += (val / (len(chord) * 1.4)) * env * 0.5
    for bt in [i * 2.0 for i in range(int(total / 2.0))]:
        chord = chords[int(bt / cl) % 4]
        f = chord[int(bt / 2.0) % 3] * 2.0
        s0 = int(bt * SR); s1 = min(n, s0 + int(1.8 * SR))
        for k in range(s0, s1):
            t = (k - s0) / SR
            buf[k] += 0.18 * math.exp(-3.0 * t) * math.sin(2 * math.pi * f * t)
    peak = max(abs(x) for x in buf) or 1.0
    scale = 0.9 / peak
    out = os.path.join(AUDIO, "music.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        pcm = array.array("h", (int(max(-1, min(1, x * scale)) * 32767) for x in buf))
        if sys.byteorder == "big":
            pcm.byteswap()
        w.writeframes(pcm.tobytes())


def mix(voices, durations, total):
    n = int((total + 0.5) * SR)
    L = array.array("f", [0.0]) * n; R = array.array("f", [0.0]) * n
    music = read_wav_mono(os.path.join(AUDIO, "music.wav"))
    for i in range(min(n, len(music))):
        v = music[i] * MUSIC_GAIN; L[i] += v; R[i] += v
    for i, (vp, dur) in enumerate(zip(voices, durations)):
        start_slide = sum(durations[j] + LEAD + TAIL for j in range(i)) - max(0, i - 1) * FADE
        s0 = int((start_slide + LEAD) * SR)
        for k, sample in enumerate(read_wav_mono(vp)):
            idx = s0 + k
            if idx >= n:
                break
            L[idx] += sample * VOICE_GAIN; R[idx] += sample * VOICE_GAIN
    fn = int(1.5 * SR)
    for k in range(fn):
        idx = n - fn + k
        if 0 <= idx < n:
            g = 1.0 - k / fn; L[idx] *= g; R[idx] *= g
    peak = max(max(abs(x) for x in L), max(abs(x) for x in R)) or 1.0
    g = 0.89 / peak
    for i in range(n):
        L[i] *= g; R[i] *= g
    out = os.path.join(AUDIO, "mixed.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        pcm = array.array("h")
        for i in range(n):
            pcm.append(int(max(-1, min(1, L[i])) * 32767))
            pcm.append(int(max(-1, min(1, R[i])) * 32767))
        if sys.byteorder == "big":
            pcm.byteswap()
        w.writeframes(pcm.tobytes())
    return out


def assemble(durations, mixed, total):
    d = [dur + LEAD + TAIL for dur in durations]
    n = len(SLIDES)
    inputs = []
    for i, name in enumerate(SLIDES):
        inputs += ["-loop", "1", "-t", f"{d[i]:.3f}", "-framerate", "30",
                   "-i", os.path.join(FRAMES, name)]
    inputs += ["-i", mixed]
    fc = []; prev = "[0:v]"; offset = 0.0
    for k in range(n - 1):
        offset += d[k] - FADE
        label = f"[v{k+1}]"
        fc.append(f"{prev}[{k+1}:v]xfade=transition=fade:duration={FADE}:offset={offset:.3f}{label}")
        prev = label
    fc.append(f"{prev}fade=t=in:st=0:d=0.5,fade=t=out:st={total-1.0:.3f}:d=1.0[vout]")
    out = os.path.join(HERE, "lifepath_judge.mp4")
    cmd = [FFMPEG, "-y", *inputs, "-filter_complex", ";".join(fc),
           "-map", "[vout]", "-map", f"{n}:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", out]
    subprocess.run(cmd, check=True, capture_output=True)
    return out


def main():
    voices = [os.path.join(AUDIO, f"voice{i}.wav") for i in range(1, len(NARRATION) + 1)]
    if not all(os.path.isfile(v) for v in voices):
        print("1) Generating English narration (Aria) ...")
        asyncio.run(gen_voices())
    else:
        print("1) Reusing narration")
    durations = [wav_duration(v) for v in voices]
    d = [dur + LEAD + TAIL for dur in durations]
    total = sum(d) - (len(SLIDES) - 1) * FADE
    print(f"2) Video length: {total:.1f}s ({int(total//60)}:{int(total%60):02d})")
    if total < 120:
        print("   WARNING: under 2 minutes!")
    print("3) Music ..."); synth_music(total + 0.5)
    print("4) Mix ..."); mixed = mix(voices, durations, total)
    print("5) Assemble ..."); out = assemble(durations, mixed, total)
    print(f"\nDone: {out} ({os.path.getsize(out)/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
