"""Shared helpers to render judge-facing evidence pages (Day 6).

Pages are self-contained HTML with inline CSS and inline SVG so they can be
opened anywhere and screenshotted for the Devpost submission.
"""

import datetime
from pathlib import Path

BASE_STYLE = """
<style>
  :root { --blue:#2563eb; --green:#16a34a; --red:#dc2626; --muted:#6b7280; }
  * { box-sizing: border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
         background:#f5f7fa; color:#1f2937; }
  .wrap { max-width: 900px; margin: 0 auto; padding: 24px 16px 48px; }
  h1 { margin: 0 0 4px; font-size: 26px; }
  h2 { margin: 28px 0 8px; font-size: 18px; }
  .sub { color: var(--muted); margin: 0 0 20px; }
  .card { background:#fff; border-radius:12px; padding:16px; margin-bottom:16px;
          box-shadow:0 1px 3px rgba(0,0,0,.08); }
  table { border-collapse: collapse; width: 100%; font-size: 14px; }
  th { text-align:left; color:var(--muted); font-weight:600; padding:6px 8px;
       border-bottom:1px solid #e5e7eb; }
  td { padding:6px 8px; border-bottom:1px solid #f1f3f5; vertical-align: top; }
  .badge { display:inline-block; padding:2px 10px; border-radius:999px;
           font-size:12px; font-weight:700; }
  .badge-pass { background:#dcfce7; color:var(--green); }
  .badge-fail { background:#fee2e2; color:var(--red); }
  .muted { color: var(--muted); }
  .num { font-variant-numeric: tabular-nums; font-weight:700; }
  .summary { background:#eff6ff; border:1px solid #bfdbfe; }
  .limit li { margin: 6px 0; }
  svg { display:block; margin-top:8px; }
</style>
"""


def badge(ok: bool, text: str = None) -> str:
    label = text or ("PASS" if ok else "FAIL")
    cls = "badge-pass" if ok else "badge-fail"
    return f'<span class="badge {cls}">{label}</span>'


def render_page(title: str, body_html: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} — LifePath evidence</title>
{BASE_STYLE}
</head>
<body>
<div class="wrap">
  <h1>{title}</h1>
  <p class="sub">LifePath — Global AI Builder's Challenge &middot; generated {stamp}</p>
  {body_html}
</div>
</body>
</html>
"""


def save_page(path: str | Path, title: str, body_html: str) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_page(title, body_html), encoding="utf-8")
    return out


def sparkline_svg(
    values: list[float],
    *,
    goal: float | None = None,
    width: int = 560,
    height: int = 150,
    color: str = "#2563eb",
) -> str:
    """Inline SVG polyline for a weekly balance trajectory.

    Negative points get red markers; the goal is a dashed green line.
    """
    if not values:
        return ""
    lo = min(min(values), goal if goal is not None else values[0])
    hi = max(max(values), goal if goal is not None else values[0])
    span = (hi - lo) or 1.0
    pad = 10
    w, h = width, height

    def x(i: int) -> float:
        return pad + (w - 2 * pad) * (i / max(1, len(values) - 1))

    def y(v: float) -> float:
        return h - pad - (h - 2 * pad) * ((v - lo) / span)

    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
    negs = "".join(
        f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="4" fill="#dc2626"/>'
        for i, v in enumerate(values)
        if v < 0
    )
    goal_line = ""
    if goal is not None:
        gy = y(goal)
        goal_line = (
            f'<line x1="{pad}" y1="{gy:.1f}" x2="{w - pad}" y2="{gy:.1f}" '
            f'stroke="#16a34a" stroke-width="2" stroke-dasharray="6,6"/>'
            f'<text x="{w - pad}" y="{gy - 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="#16a34a">goal {goal:g}</text>'
        )
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'xmlns="http://www.w3.org/2000/svg">'
        f'<rect width="{w}" height="{h}" fill="#fff" rx="8"/>'
        f'{goal_line}'
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/>'
        f"{negs}"
        f"</svg>"
    )
