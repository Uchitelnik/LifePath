"""Build the LifePath promo video: narration (female TTS) + ambient music + slides.

Pipeline (all local, no cloud):
  1. Synthesize each narration line with Windows SAPI (Microsoft Zira, female).
  2. Generate a quiet, positive ambient music bed in pure Python (I-V-vi-IV pads).
  3. Mix narration over the music at the right slide offsets.
  4. Assemble the 8 slide frames with crossfades + the mixed audio via ffmpeg.

Run:  .venv\\Scripts\\python.exe promo\\build_promo.py
Output: promo/lifepath_promo.mp4
"""

import array
import math
import os
import struct
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(HERE, "frames")
AUDIO = os.path.join(HERE, "audio")
FFMPEG = os.environ.get(
    "FFMPEG_BIN",
    r"C:\Users\Admin\AppData\Local\Temp\opencode\ffmpeg\ffmpeg\bin\ffmpeg.exe",
)

SR = 44100
FADE = 0.5          # crossfade between slides (seconds)
LEAD = 0.45         # silence before narration on each slide
TAIL = 0.85         # silence after narration on each slide
MUSIC_GAIN = 0.10   # quiet bed under the voice
VOICE_GAIN = 0.95   # leave headroom so voice + music never clip

NARRATION = [
    "Meet LifePath — the savings planner built for teenagers. Dream it, plan it, get it.",
    "Saving for a dream purchase is hard when pocket money just disappears. LifePath shows exactly where every dollar goes.",
    "Just upload a screenshot of the thing you want. The AI reads the price, your income and your spending, and builds a real week-by-week plan.",
    "Plan A is your current pace. Move the sliders, and Plan B shows how much faster you will get there.",
    "Life happens. Test a surprise expense, and see exactly how your plan survives it, before it happens.",
    "Built for teens: no email, no personal data. And the AI never suggests loans, crypto, or skipping meals.",
    "The AI only reads your screenshots. Every number comes from our own tested Python engine — the same answer, every single time.",
    "Bankaroo needs a parent to set it up. Cleo wants your real bank account. Mydoh makes you type every number by hand. LifePath? Snap a screenshot, and the AI reads it. No typing, no bank access, no personal data. Simply easier.",
    "LifePath. Dream it. Plan it. Get it. Try it today.",
]

# Frame order for the final video (comparison slide inserted before the outro).
SLIDES = [
    "slide1.png", "slide2.png", "slide3.png", "slide4.png", "slide5.png",
    "slide6.png", "slide7.png", "slide_compare.png", "slide8.png",
]


# ---------------------------------------------------------------------------
# 1. Narration via Windows SAPI (female voice)
# ---------------------------------------------------------------------------


def synth_narration() -> list[str]:
    os.makedirs(AUDIO, exist_ok=True)
    ps_lines = [
        "Add-Type -AssemblyName System.Speech",
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer",
        '$s.SelectVoice("Microsoft Zira Desktop")',
        "$s.Rate = 0",
        "$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(44100, "
        "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, "
        "[System.Speech.AudioFormat.AudioChannel]::Stereo)",
    ]
    paths = []
    for i, text in enumerate(NARRATION, start=1):
        out = os.path.join(AUDIO, f"voice{i}.wav")
        paths.append(out)
        safe = text.replace('"', '`"')
        ps_lines.append(f'$s.SetOutputToWaveFile("{out}", $fmt)')
        ps_lines.append(f'$s.Speak("{safe}")')
    ps_lines.append("$s.Dispose()")
    ps_path = os.path.join(HERE, "tts.ps1")
    with open(ps_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(ps_lines))
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path],
        check=True,
    )
    return paths


def wav_duration(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


def read_wav_mono(path: str) -> array.array:
    """Read a WAV and return mono float samples in [-1, 1] at SR."""
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR, f"{path}: expected {SR} Hz"
        n = w.getnframes()
        ch = w.getnchannels()
        raw = w.readframes(n)
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()
    if ch == 2:
        mono = array.array(
            "f", ((samples[i] + samples[i + 1]) / 2 / 32768.0 for i in range(0, len(samples), 2))
        )
    else:
        mono = array.array("f", (s / 32768.0 for s in samples))
    return mono


# ---------------------------------------------------------------------------
# 2. Quiet positive ambient music (pure Python)
# ---------------------------------------------------------------------------


def synth_music(total_seconds: float) -> str:
    """I-V-vi-IV pad progression with a soft bell arpeggio. Mono, quiet."""
    n = int(total_seconds * SR)
    # Chord frequencies (Hz): C, G, Am, F — the classic uplifting progression.
    chords = [
        [261.63, 329.63, 392.00],   # C
        [196.00, 246.94, 293.66],   # G
        [220.00, 261.63, 329.63],   # Am
        [174.61, 220.00, 261.63],   # F
    ]
    chord_len = 8.0
    buf = array.array("f", [0.0]) * n

    # Pad: each chord sustains chord_len with a slow attack/release, overlapping.
    for start in [i * chord_len for i in range(int(math.ceil(total_seconds / chord_len)))]:
        chord = chords[int(start / chord_len) % len(chords)]
        s0 = int(start * SR)
        s1 = min(n, int((start + chord_len + 1.0) * SR))  # +1s release overlap
        seg_len = s1 - s0
        for k in range(seg_len):
            t = k / SR
            # envelope: 1.5s attack, hold, 1.5s release
            env = min(1.0, t / 1.5) * min(1.0, (seg_len / SR - t) / 1.5)
            env = max(0.0, env)
            val = 0.0
            for f in chord:
                val += math.sin(2 * math.pi * f * t)
                val += 0.4 * math.sin(2 * math.pi * (f / 2) * t)  # sub octave
            buf[s0 + k] += (val / (len(chord) * 1.4)) * env * 0.5

    # Soft bell arpeggio: a chord tone an octave up every 2s, exponential decay.
    bell_times = [i * 2.0 for i in range(int(total_seconds / 2.0))]
    for bt in bell_times:
        chord = chords[int(bt / chord_len) % len(chords)]
        f = chord[int(bt / 2.0) % len(chord)] * 2.0
        s0 = int(bt * SR)
        dur = 1.8
        s1 = min(n, s0 + int(dur * SR))
        for k in range(s0, s1):
            t = (k - s0) / SR
            env = math.exp(-3.0 * t)
            buf[k] += 0.18 * env * math.sin(2 * math.pi * f * t)

    # Normalize gently and write mono WAV.
    peak = max(abs(x) for x in buf) or 1.0
    scale = 0.9 / peak
    out = os.path.join(AUDIO, "music.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        pcm = array.array("h", (int(max(-1.0, min(1.0, x * scale)) * 32767) for x in buf))
        if sys.byteorder == "big":
            pcm.byteswap()
        w.writeframes(pcm.tobytes())
    return out


# ---------------------------------------------------------------------------
# 3. Mix narration + music
# ---------------------------------------------------------------------------


def mix(voice_paths: list[str], durations: list[float], total: float) -> str:
    n = int((total + 0.5) * SR)
    left = array.array("f", [0.0]) * n
    right = array.array("f", [0.0]) * n

    # Music bed (mono -> both channels), quiet.
    music = read_wav_mono(os.path.join(AUDIO, "music.wav"))
    for i in range(min(n, len(music))):
        v = music[i] * MUSIC_GAIN
        left[i] += v
        right[i] += v

    # Narration placed at each slide's fully-visible moment + LEAD.
    for i, (vp, dur) in enumerate(zip(voice_paths, durations)):
        d_i = dur + LEAD + TAIL
        start_slide = sum(durations[j] + LEAD + TAIL for j in range(i)) - max(0, i - 1) * FADE
        t0 = start_slide + LEAD
        s0 = int(t0 * SR)
        voice = read_wav_mono(vp)
        for k, sample in enumerate(voice):
            idx = s0 + k
            if idx >= n:
                break
            left[idx] += sample * VOICE_GAIN
            right[idx] += sample * VOICE_GAIN

    # Fade out the last 1.5s.
    fade_n = int(1.5 * SR)
    for k in range(fade_n):
        idx = n - fade_n + k
        if 0 <= idx < n:
            g = 1.0 - k / fade_n
            left[idx] *= g
            right[idx] *= g

    # Normalize to a comfortable peak (fixes the old clipping "noise" bug and
    # keeps the voice at a consistent, audible level).
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right)) or 1.0
    g = 0.89 / peak
    for i in range(n):
        left[i] *= g
        right[i] *= g

    out = os.path.join(AUDIO, "mixed.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        pcm = array.array("h")
        for i in range(n):
            l = int(max(-1.0, min(1.0, left[i])) * 32767)
            r = int(max(-1.0, min(1.0, right[i])) * 32767)
            pcm.append(l)
            pcm.append(r)
        if sys.byteorder == "big":
            pcm.byteswap()
        w.writeframes(pcm.tobytes())
    return out


# ---------------------------------------------------------------------------
# 4. ffmpeg assembly
# ---------------------------------------------------------------------------


def assemble(durations: list[float], mixed: str, total: float) -> str:
    d = [dur + LEAD + TAIL for dur in durations]
    n = len(SLIDES)
    inputs = []
    for i, name in enumerate(SLIDES):
        inputs += ["-loop", "1", "-t", f"{d[i]:.3f}", "-framerate", "30",
                   "-i", os.path.join(FRAMES, name)]
    inputs += ["-i", mixed]

    # xfade chain
    fc = []
    prev = "[0:v]"
    offset = 0.0
    for k in range(n - 1):
        offset += d[k] - FADE
        label = f"[v{k+1}]"
        fc.append(f"{prev}[{k+1}:v]xfade=transition=fade:duration={FADE}:offset={offset:.3f}{label}")
        prev = label
    fc.append(f"{prev}fade=t=in:st=0:d=0.5,fade=t=out:st={total-1.0:.3f}:d=1.0[vout]")
    filter_complex = ";".join(fc)

    out = os.path.join(HERE, "lifepath_promo.mp4")
    cmd = [FFMPEG, "-y", *inputs,
           "-filter_complex", filter_complex,
           "-map", "[vout]", "-map", f"{n}:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", out]
    print("Running ffmpeg ...")
    subprocess.run(cmd, check=True)
    return out


def main() -> int:
    audio_only = "--audio" in sys.argv
    print("1) Synthesizing narration (female voice) ...")
    expected = [os.path.join(AUDIO, f"voice{i}.wav") for i in range(1, len(NARRATION) + 1)]
    if all(os.path.isfile(p) for p in expected):
        voices = expected
        print("   (reusing existing voice files)")
    else:
        voices = synth_narration()
    durations = [wav_duration(p) for p in voices]
    for i, dur in enumerate(durations, 1):
        print(f"   voice{i}: {dur:.2f}s")

    d = [dur + LEAD + TAIL for dur in durations]
    total = sum(d) - (len(SLIDES) - 1) * FADE
    print(f"2) Video length: {total:.1f}s")

    print("3) Synthesizing ambient music ...")
    music_path = os.path.join(AUDIO, "music.wav")
    if os.path.isfile(music_path):
        print("   (reusing existing music)")
    else:
        synth_music(total + 0.5)

    print("4) Mixing narration + music ...")
    mixed = mix(voices, durations, total)

    if audio_only:
        print(f"\nAudio ready: {mixed} (video assembly skipped)")
        return 0

    if not os.path.isfile(FFMPEG):
        print(f"ffmpeg not found at {FFMPEG}; set FFMPEG_BIN env var.")
        return 1
    print("5) Assembling video ...")
    out = assemble(durations, mixed, total)
    print(f"\nDone: {out} ({os.path.getsize(out)/1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
