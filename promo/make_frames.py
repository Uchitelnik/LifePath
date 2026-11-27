"""Wrap each real screenshot in a branded 1280x720 frame with a title + criterion badge.

Run:  .venv\\Scripts\\python.exe promo\\make_frames.py
Output: promo/frames2/*.png  (the frames used by the judge video)
"""

import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "shots")
OUT = os.path.join(HERE, "frames2")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
os.makedirs(OUT, exist_ok=True)

BG = ("radial-gradient(900px 600px at 12% -10%, rgba(37,99,235,0.35), transparent 60%),"
      "radial-gradient(900px 600px at 105% 110%, rgba(124,58,237,0.3), transparent 60%),"
      "linear-gradient(150deg,#0b1220 0%,#101b33 100%)")

MARK = ('<svg viewBox="0 0 32 32" width="30" height="30"><rect width="32" height="32" rx="9" fill="#2563eb"/>'
        '<path d="M9 21.5v-6M14 21.5V10M19 21.5v-9.5M24 21.5V7" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/></svg>')

# key, image (None = branded-only), title, badge, caption
SHOTS_DEF = [
    ("01_intro", None, "LifePath", "V1", "A savings planner built for teenagers, 14 to 18."),
    ("02_register", "register.png", "Sign up with just a nickname", "V3",
     "No email, no phone, no real name — passwords are stored only as secure hashes."),
    ("03_upload", "upload.png", "Snap a screenshot + a receipt", "R1",
     "Upload the product and a receipt, then press Analyze with AI."),
    ("04_table", "table.png", "The AI reads it & tags every source", "A1 · A2 · D",
     "Every number shows where it came from — and you can edit any cell in one click."),
    ("05_chart", "chart.png", "Plan A vs Plan B — one goal", "D1–D4",
     "Two curves and a goal line. The layout never jumps."),
    ("06_slider", "slider.png", "Move the sliders → weeks faster", "R1 · D",
     "Plan B shows how much sooner you will reach the goal."),
    ("07_stress", "stress.png", "Stress-test any week", "R1 · D",
     "A surprise expense is flagged instantly — cash gap at week 2."),
    ("08_saved", "saved.png", "Save & come back anytime", "R1 · V3",
     "Your plan is stored and still there after a refresh."),
    ("09_failure", "failure.png", "Bad input? Your plan stays safe", "R3",
     "A cat instead of a product gives a clear hint — nothing is lost."),
    ("10_r2", "ev_r2.png", "4 calculator tests — all pass", "R2",
     "Two simple cases, a repeat, and a complex 52-week plan."),
    ("11_a2", "ev_a2.png", "10/10 vs 3/10 for a raw LLM", "A2",
     "LifePath's deterministic engine beats the raw model on exact weeks."),
    ("12_a3", "ev_a3.png", "Accuracy: 20/20 examples", "A3",
     "Extraction, images and guardrail provocations — with honest limitations."),
    ("13_a4", "ev_a4.png", "Real AI bugs, caught & fixed", "A4",
     "Three bugs found by human-run tests and fixed before shipping."),
    ("14_v2", "USE_COMPARE", "Easier than the alternatives", "V2",
     "No manual entry, no bank access — just a screenshot."),
    ("15_outro", None, "LifePath", "—", "Dream it. Plan it. Get it.  ·  github.com/Uchitelnik/LifePath"),
]


def composite_html(title, badge, caption, img_rel):
    img_block = ""
    if img_rel:
        img_block = (
            '<div style="position:absolute;top:104px;left:50%;transform:translateX(-50%);'
            'width:1180px;height:540px;display:flex;align-items:center;justify-content:center;">'
            f'<img src="{img_rel}" style="max-width:100%;max-height:100%;object-fit:contain;'
            'border-radius:14px;box-shadow:0 24px 70px rgba(2,6,23,0.65);background:#fff;">'
            '</div>'
        )
    else:
        # branded-only (intro / outro): big centered mark + tagline
        img_block = (
            '<div style="position:absolute;inset:0;display:flex;flex-direction:column;'
            'align-items:center;justify-content:center;text-align:center;">'
            '<svg viewBox="0 0 32 32" width="110" height="110" style="filter:drop-shadow(0 8px 30px rgba(59,130,246,0.55));">'
            '<rect width="32" height="32" rx="9" fill="#2563eb"/>'
            '<path d="M9 21.5v-6M14 21.5V10M19 21.5v-9.5M24 21.5V7" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/></svg>'
            '<div style="font-size:80px;font-weight:800;margin-top:24px;">Life<span style="color:#60a5fa;">Path</span></div>'
            '<div style="font-size:34px;font-weight:700;margin-top:18px;background:linear-gradient(90deg,#60a5fa,#a78bfa);'
            '-webkit-background-clip:text;background-clip:text;color:transparent;">Dream it. Plan it. Get it.</div>'
            '</div>'
        )
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{width:1280px;height:720px;overflow:hidden;position:relative;
font-family:'Segoe UI',sans-serif;color:#f1f5f9;background:{BG};}}
</style></head><body>
<div style="position:absolute;top:30px;left:48px;display:flex;align-items:center;gap:10px;
font-size:20px;font-weight:800;color:#93c5fd;">{MARK} LifePath</div>
<div style="position:absolute;top:34px;left:220px;font-size:32px;font-weight:800;">{title}</div>
<div style="position:absolute;top:40px;right:48px;background:rgba(96,165,250,0.15);
border:1px solid rgba(96,165,250,0.5);color:#93c5fd;border-radius:999px;padding:6px 18px;
font-size:18px;font-weight:700;">{badge}</div>
{img_block}
<div style="position:absolute;bottom:22px;left:64px;right:64px;text-align:center;
font-size:19px;color:#94a3b8;">{caption}</div>
</body></html>"""


def main():
    for key, img, title, badge, caption in SHOTS_DEF:
        if img == "USE_COMPARE":
            shutil.copy(os.path.join(HERE, "frames", "slide_compare.png"),
                        os.path.join(OUT, f"{key}.png"))
            print(f"{key}: reused comparison slide")
            continue
        img_rel = f"../shots/{img}" if img else None
        html = composite_html(title, badge, caption, img_rel)
        html_path = os.path.join(OUT, f"{key}.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        png = os.path.join(OUT, f"{key}.png")
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--force-device-scale-factor=1", "--window-size=1280,720",
             "--virtual-time-budget=3000", f"--screenshot={png}",
             "file:///" + html_path.replace("\\", "/")],
            check=True, capture_output=True,
        )
        print(f"{key}: {os.path.getsize(png)//1024} KB")


if __name__ == "__main__":
    main()
