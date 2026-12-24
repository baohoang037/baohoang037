import datetime
import json
import math
import os
import urllib.request

USERNAME = os.environ.get("USERNAME", "baohoang037")
TOKEN = os.environ["GITHUB_TOKEN"]
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "assets/contribution-landscape.svg")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""


def fetch_calendar(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "contribution-landscape-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def color_tier(count: int):
    # (top, left, right, stroke)
    if count == 0:
        return ("#1d223a", "#14182b", "#0f1220", "#2f3658")
    if count <= 2:
        return ("#6ee7d2", "#3db5a2", "#288475", "#8bf2e0")
    if count <= 5:
        return ("#b49bff", "#8366de", "#6146b8", "#c9b6ff")
    if count <= 9:
        return ("#f980b8", "#cf528d", "#a13568", "#fca4cd")
    return ("#fcd34d", "#d99226", "#a86c16", "#fde68a")


def iso_poly(points) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def render_cube(x0, y0, u, v, h, colors, flat=False) -> str:
    top_c, left_c, right_c, stroke_c = colors
    p00 = (x0, y0)
    p10 = (x0 + u[0], y0 + u[1])
    p11 = (x0 + u[0] + v[0], y0 + u[1] + v[1])
    p01 = (x0 + v[0], y0 + v[1])

    if flat:
        return (
            f'<polygon points="{iso_poly([p00, p10, p11, p01])}" '
            f'fill="{top_c}" stroke="{stroke_c}" stroke-width="0.65" '
            f'stroke-linejoin="round"/>'
        )

    p00_t = (p00[0], p00[1] - h)
    p10_t = (p10[0], p10[1] - h)
    p11_t = (p11[0], p11[1] - h)
    p01_t = (p01[0], p01[1] - h)

    return (
        f'<polygon points="{iso_poly([p01_t, p11_t, p11, p01])}" '
        f'fill="{left_c}" stroke="{left_c}" stroke-width="0.35" stroke-linejoin="round"/>'
        f'<polygon points="{iso_poly([p11_t, p10_t, p10, p11])}" '
        f'fill="{right_c}" stroke="{right_c}" stroke-width="0.35" stroke-linejoin="round"/>'
        f'<polygon points="{iso_poly([p00_t, p10_t, p11_t, p01_t])}" '
        f'fill="{top_c}" stroke="{stroke_c}" stroke-width="0.45" stroke-linejoin="round"/>'
    )


def generate_svg(calendar: dict) -> str:
    weeks = calendar["weeks"]
    days = []
    monthly = {}

    for week in weeks:
        for d in week["contributionDays"]:
            days.append(d)
            dt = datetime.date.fromisoformat(d["date"])
            key = (dt.year, dt.month)
            monthly[key] = monthly.get(key, 0) + d["contributionCount"]

    total = calendar["totalContributions"]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    best_day = max((d["contributionCount"] for d in days), default=0)

    longest_streak = 0
    cur_streak = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur_streak += 1
            longest_streak = max(longest_streak, cur_streak)
        else:
            cur_streak = 0

    first_dt = datetime.date.fromisoformat(days[0]["date"])
    last_dt = datetime.date.fromisoformat(days[-1]["date"])
    date_range = f"{first_dt.strftime('%d %b %Y')} – {last_dt.strftime('%d %b %Y')}"
    streak_label = f"{longest_streak} day" if longest_streak == 1 else f"{longest_streak} days"

    # Isometric grid geometry
    num_weeks = len(weeks)
    u = (869.0 / max(num_weeks, 52), 4.1)
    v = (-14.5, 8.8)
    gap = 0.08
    u_in = (u[0] * (1 - gap), u[1] * (1 - gap))
    v_in = (v[0] * (1 - gap), v[1] * (1 - gap))
    ox, oy = 192.0, 285.0
    scale_max = max(best_day, 10)

    # Build grid + month labels
    grid_parts = []
    month_labels = []
    last_labeled_month = None
    last_label_week = -10

    for w_idx, week in enumerate(weeks):
        slot_counts = [None] * 7
        week_month_start = None
        for d in week["contributionDays"]:
            dt = datetime.date.fromisoformat(d["date"])
            row = (dt.weekday() + 1) % 7  # Sun=0 .. Sat=6
            slot_counts[row] = d["contributionCount"]
            if dt.day == 1 or (w_idx == 0 and row == 0):
                week_month_start = dt

        if week_month_start is not None:
            m_key = (week_month_start.year, week_month_start.month)
            if m_key != last_labeled_month and (w_idx - last_label_week) >= 3:
                px = ox + w_idx * u[0] + 7 * v[0]
                py = oy + w_idx * u[1] + 7 * v[1]
                month_labels.append(
                    f'<line x1="{px:.1f}" y1="{py + 3:.1f}" x2="{px:.1f}" y2="{py + 9:.1f}" '
                    f'stroke="#475569" stroke-width="1"/>'
                    f'<text x="{px - 2:.1f}" y="{py + 25:.1f}" fill="#94a3b8" '
                    f'font-size="13" font-weight="500">{week_month_start.strftime("%b")}</text>'
                )
                last_labeled_month = m_key
                last_label_week = w_idx

        for d_idx in range(7):
            cnt = slot_counts[d_idx]
            x0 = ox + w_idx * u[0] + d_idx * v[0] + (u[0] + v[0]) * (gap / 2)
            y0 = oy + w_idx * u[1] + d_idx * v[1] + (u[1] + v[1]) * (gap / 2)
            if cnt is None:
                grid_parts.append(
                    render_cube(x0, y0, u_in, v_in, 0, ("#15192e", "#111426", "#0d101f", "#232a47"), flat=True)
                )
            elif cnt == 0:
                grid_parts.append(render_cube(x0, y0, u_in, v_in, 0, color_tier(0), flat=True))
            else:
                h = 8.0 + 84.0 * ((cnt / scale_max) ** 0.72)
                grid_parts.append(render_cube(x0, y0, u_in, v_in, h, color_tier(cnt), flat=False))

    # Monthly totals mini chart (latest 12 months)
    m_keys = sorted(monthly.keys())[-12:]
    m_vals = [monthly[k] for k in m_keys]
    peak_val = max(m_vals, default=0)
    peak_idx = m_vals.index(peak_val) if m_vals else 0
    peak_dt = datetime.date(m_keys[peak_idx][0], m_keys[peak_idx][1], 1) if m_keys else last_dt
    peak_text = f"Peak {peak_dt.strftime('%b %Y')} · {peak_val}"

    bar_parts = []
    chart_x, base_y, max_bh = 68, 572, 48
    denom = max(peak_val, 1)
    for i, k in enumerate(m_keys):
        val = monthly[k]
        bx = chart_x + i * 25
        if val == 0:
            bar_parts.append(
                f'<rect x="{bx}" y="{base_y - 2}" width="14" height="2" rx="1" fill="#2d3555"/>'
            )
        else:
            bh = max(4.0, max_bh * (val / denom))
            fill_c = "#6ee7d2" if i == peak_idx else "#7e96ff"
            bar_parts.append(
                f'<rect x="{bx}" y="{base_y - bh:.1f}" width="14" height="{bh:.1f}" rx="3" fill="{fill_c}"/>'
            )
        if i in (0, 3, 6, 9, len(m_keys) - 1):
            lbl = datetime.date(k[0], k[1], 1).strftime("%b")
            bar_parts.append(
                f'<text x="{bx + 7}" y="{base_y + 18}" text-anchor="middle" '
                f'fill="#94a3b8" font-size="11.5" font-weight="500">{lbl}</text>'
            )

    # Legend swatches
    legend_items = [
        ("0", color_tier(0), True),
        ("1–2", color_tier(1), False),
        ("3–5", color_tier(4), False),
        ("6–9", color_tier(7), False),
        ("10+", color_tier(12), False),
    ]
    legend_parts = []
    lu, lv = (11.5, 2.9), (-10.0, 6.0)
    for idx, (label, colors, is_flat) in enumerate(legend_items):
        lx = 560 + idx * 116
        ly = 647
        legend_parts.append(render_cube(lx, ly, lu, lv, 5.0, colors, flat=is_flat))
        legend_parts.append(
            f'<text x="{lx + 21}" y="{ly + 8}" fill="#cbd5e1" font-size="13" font-weight="500">{label}</text>'
        )

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 685" width="100%"
     font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#13162b"/>
      <stop offset="55%" stop-color="#0f1122"/>
      <stop offset="100%" stop-color="#1b1535"/>
    </linearGradient>
    <radialGradient id="glow" cx="76%" cy="56%" r="48%">
      <stop offset="0%" stop-color="#6366f1" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#6366f1" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="0.9" fill="#94a3b8" fill-opacity="0.12"/>
    </pattern>
  </defs>

  <!-- Card Background -->
  <rect width="1160" height="685" rx="24" fill="url(#bg)"/>
  <rect width="1160" height="685" rx="24" fill="url(#dots)"/>
  <rect width="1160" height="685" rx="24" fill="url(#glow)"/>
  <rect x="0.75" y="0.75" width="1158.5" height="683.5" rx="23.5" fill="none" stroke="#2d3454" stroke-width="1.5"/>

  <!-- Subtle PCB Trace Accents -->
  <g fill="none" stroke="#818cf8" stroke-opacity="0.18" stroke-width="1.2">
    <path d="M 555 58 L 760 58 L 784 74 L 848 74"/>
    <circle cx="551" cy="58" r="3.5"/>
    <path d="M 942 292 L 1015 292 L 1032 278 L 1110 278"/>
    <circle cx="938" cy="292" r="3.5"/>
    <path d="M 1018 338 L 1072 338 L 1088 322 L 1158 322"/>
    <circle cx="1014" cy="338" r="3"/>
  </g>

  <!-- Header -->
  <text x="50" y="72" fill="#f8fafc" font-size="38" font-weight="800" letter-spacing="-0.6">A year on GitHub</text>
  <rect x="850" y="38" width="260" height="42" rx="21" fill="#171a33" fill-opacity="0.8" stroke="#334155" stroke-width="1"/>
  <text x="980" y="64" text-anchor="middle" fill="#cbd5e1" font-size="14" font-weight="500">{date_range}</text>

  <!-- 4 KPI Cards -->
  <g>
    <rect x="50" y="104" width="250" height="80" rx="14" fill="#171a33" fill-opacity="0.75" stroke="#334155" stroke-width="1"/>
    <text x="72" y="132" fill="#94a3b8" font-size="13.5" font-weight="500">Contributions</text>
    <text x="72" y="168" fill="#6ee7d2" font-size="30" font-weight="800">{total}</text>

    <rect x="320" y="104" width="250" height="80" rx="14" fill="#171a33" fill-opacity="0.75" stroke="#334155" stroke-width="1"/>
    <text x="342" y="132" fill="#94a3b8" font-size="13.5" font-weight="500">Active days</text>
    <text x="342" y="168" fill="#a5b4fc" font-size="30" font-weight="800">{active_days}</text>

    <rect x="590" y="104" width="250" height="80" rx="14" fill="#171a33" fill-opacity="0.75" stroke="#334155" stroke-width="1"/>
    <text x="612" y="132" fill="#94a3b8" font-size="13.5" font-weight="500">Longest streak</text>
    <text x="612" y="168" fill="#f980b8" font-size="30" font-weight="800">{streak_label}</text>

    <rect x="860" y="104" width="250" height="80" rx="14" fill="#171a33" fill-opacity="0.75" stroke="#334155" stroke-width="1"/>
    <text x="882" y="132" fill="#94a3b8" font-size="13.5" font-weight="500">Best day</text>
    <text x="882" y="168" fill="#fcd34d" font-size="30" font-weight="800">{best_day}</text>
  </g>

  <!-- 3D Isometric Contribution Landscape -->
  <g>
    {''.join(grid_parts)}
    {''.join(month_labels)}
  </g>

  <!-- Monthly Totals Card -->
  <rect x="50" y="476" width="335" height="126" rx="14" fill="#141830" fill-opacity="0.88" stroke="#334155" stroke-width="1"/>
  <text x="68" y="502" fill="#e2e8f0" font-size="13.5" font-weight="600">Monthly totals</text>
  <text x="368" y="502" text-anchor="end" fill="#94a3b8" font-size="12" font-weight="500">{peak_text}</text>
  <line x1="68" y1="572" x2="368" y2="572" stroke="#2d3555" stroke-width="1"/>
  {''.join(bar_parts)}

  <!-- Footer Legend -->
  <line x1="50" y1="622" x2="1110" y2="622" stroke="#2d3454" stroke-width="1"/>
  <text x="50" y="655" fill="#cbd5e1" font-size="13.5" font-weight="500">Contributions per day</text>
  <g>
    {''.join(legend_parts)}
  </g>
</svg>
"""
    return svg


def main():
    calendar = fetch_calendar(USERNAME, TOKEN)
    svg = generate_svg(calendar)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Generated {OUTPUT_PATH} ({calendar['totalContributions']} contributions)")


if __name__ == "__main__":
    main()
