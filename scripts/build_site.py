"""README.md から公開ページ (site/index.html) を生成する。標準ライブラリのみ使用。

使い方: python3 scripts/build_site.py
"""

import json
import math
import random
import re
import shutil
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/seven320/100_dreams"
PAGE_URL = "https://seven320.github.io/100_dreams/"
PROFILE_URL = "https://denden.app/"
# 写真とフォントはプロフィールサイト (seven320/seven320.github.io) のものを使う
ASSETS = "https://seven320.github.io"

HORIZON = 630  # 湖面と山の境目の y

# 達成した項目に付ける写真: README の項目名 -> (ファイル名, 一言, 代替テキスト)
PHOTOS = {
    "南極に行く": ("antarctica-1", "パラダイス湾のペンギン", "南極の雪の上を歩くペンギン。背後の湾に客船と氷山がある。"),
    "ウユニ塩湖に行く": ("bolivia-1", "ウユニ塩湖の鏡張り", "ウユニ塩湖の水面に並ぶ椅子。青空と雲が鏡のように映る。"),
    "ペトラ遺跡に行く": ("jordan-1", "ペトラ遺跡の野良猫", "ペトラ遺跡の柱と赤い岩壁を背に横を向く猫。"),
    "ラダックに行く": ("ladakh-1", "レーの寺院", "レーの寺院の中庭に渡された色とりどりの祈祷旗。"),
    "ガラパゴス諸島に行く": ("ecuador-1", "アシカと遊ぶ", "桟橋に座るアシカと、かがんで顔を近づける人。"),
    "エベレストを見る": ("nepal-1", "チュクンリ山", "チュクンリ山から望む雪山の連なり。谷を雲が覆う。"),
    "イルカと泳ぐ": ("hawaii-1", "ハワイの夕暮れ", "夕暮れのハワイの浜辺。水平線にヤシの木が並ぶ。"),
    "ラクダに乗る": ("mongolia-2", "草原のラクダ", "広い草原に立つラクダ。遠くに白いゲルが見える。"),
}

ITEM = re.compile(r"^- \[([ xX])\] (.+)$")
NOTE = re.compile(r"^\s+- (.+)$")
HEADING = re.compile(r"^## (.+)$")


def parse(text):
    """チェックボックスのある見出しだけを [(見出し, 項目リスト)] で返す。"""
    sections = []
    items = None
    for number, line in enumerate(text.splitlines(), 1):
        line = line.rstrip()
        if m := HEADING.match(line):
            items = []
            sections.append((m[1].strip(), items))
        elif m := ITEM.match(line):
            if items is None:
                raise ValueError(f"README.md:{number}: 見出しより前に項目があります")
            items.append({"title": m[2].strip(), "done": m[1] != " ", "notes": []})
        elif re.match(r"^\s*[-*]\s*\[.?\]", line):
            raise ValueError(f"README.md:{number}: 項目の書式を読み取れません: {line}")
        elif (m := NOTE.match(line)) and items:
            items[-1]["notes"].append(m[1].strip())
    sections = [(name, items) for name, items in sections if items]
    if not sections:
        raise ValueError("README.md に項目が見つかりません")
    return sections


def count(items):
    return sum(item["done"] for item in items), len(items)


def ridge(layer):
    """build_ridge.py で計算した稜線の下を塗りつぶすパスを返す。"""
    data = json.loads(Path(__file__).with_name("ridge.json").read_text(encoding="utf-8"))
    points = "".join(f"L{i * data['step']} {HORIZON - y}" for i, y in enumerate(data[layer]))
    return f"M0 {HORIZON}{points}V{HORIZON + 2}H0Z"


def render_sky(items):
    """長時間露光の星空。達成した夢は明るい軌跡、これからの夢は淡い軌跡になる。"""
    pole_x, pole_y, sweep = 860, 462, math.radians(46)
    rng = random.Random(100)

    def point(radius, angle):
        return pole_x + radius * math.cos(angle), pole_y + radius * math.sin(angle)

    def place(radius):
        """軌跡の中央が空に入る角度を選ぶ。"""
        while True:
            start = rng.uniform(0, math.tau)
            x, y = point(radius, start + sweep / 2)
            if 30 < x < 1570 and -18 < y < 562:
                return start

    def arc(radius, start):
        (x1, y1), (x2, y2) = point(radius, start), point(radius, start + sweep)
        return f"M{x1:.1f} {y1:.1f}A{radius:.1f} {radius:.1f} 0 0 1 {x2:.1f} {y2:.1f}"

    radii = [34 + 800 * (i + rng.random() * 0.6) / len(items) for i in range(len(items))]
    rng.shuffle(radii)
    colors = ["#38e1c4", "#38e1c4", "#a5f3e4", "#ffffff", "#7c8cff", "#b9c2ff", "#f5c451"]
    stars = []
    for item, radius in zip(items, radii):
        path = arc(radius, place(radius))
        name = escape(item["title"], quote=True)
        if item["done"]:
            state, color, width = "lit", rng.choice(colors), rng.uniform(1.6, 3.4)
            glow = f'<path class="glow" d="{path}" pathLength="1"/>'
        else:
            state, color, width, glow = "dim", "#dfe8fa", 1.3, ""
        stars.append(
            f'<g class="trail {state}" data-name="{name}" stroke="{color}">'
            f'<path class="hit" d="{path}"/>{glow}'
            f'<path class="line" d="{path}" pathLength="1" stroke-width="{width:.1f}"/></g>'
        )
    done, total = count(items)
    return f"""<svg viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" role="img"
aria-label="{total}個の夢のうち、達成した{done}個が明るい軌跡を描く星空">
<defs>
<linearGradient id="air" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#0b0f17"/><stop offset=".45" stop-color="#12162f"/>
<stop offset=".78" stop-color="#3d437f"/>
</linearGradient>
<linearGradient id="water" gradientUnits="userSpaceOnUse" x1="0" y1="{HORIZON}" x2="0" y2="800">
<stop offset="0" stop-color="#0b0f17" stop-opacity=".25"/>
<stop offset=".55" stop-color="#0b0f17" stop-opacity=".6"/><stop offset="1" stop-color="#0b0f17"/>
</linearGradient>
<clipPath id="lake"><rect y="{HORIZON}" width="1600" height="{900 - HORIZON}"/></clipPath>
</defs>
<g id="scene">
<rect width="1600" height="900" fill="url(#air)"/>
{"".join(stars)}
<path fill="#20254b" d="{ridge("far")}"/>
<path fill="#12152b" d="{ridge("near")}"/>
</g>
<g class="mirror" clip-path="url(#lake)">
<use href="#scene" transform="translate(0 {2 * HORIZON}) scale(1 -1)"/>
</g>
<rect y="{HORIZON}" width="1600" height="{900 - HORIZON}" fill="url(#water)"/>
</svg>"""


def render_photos(items):
    done = {item["title"]: item for item in items if item["done"]}
    cards = []
    for title, (name, caption, alt) in PHOTOS.items():
        if title not in done:
            print(f"写真を省略: 達成済みの項目に「{title}」がありません", file=sys.stderr)
            continue
        cards.append(
            f'<li><img src="{ASSETS}/images/travel/{name}.webp" alt="{escape(alt, quote=True)}" '
            f'loading="lazy"><p>{escape(title)}<span>{escape(caption)}</span></p></li>'
        )
    if not cards:
        return ""
    return f"""<section class="photos">
<header><h2>叶えた景色</h2></header>
<ul>{"".join(cards)}</ul>
</section>"""


def render_section(number, name, items):
    done, total = count(items)
    rows = []
    for item in items:
        state = "done" if item["done"] else "todo"
        label = "達成" if item["done"] else "これから"
        notes = "".join(f"<span>{escape(note)}</span>" for note in item["notes"])
        notes = f'<p class="notes">{notes}</p>' if notes else ""
        rows.append(
            f'<li class="{state}"><span class="mark" role="img" aria-label="{label}"></span>'
            f'<div><p>{escape(item["title"])}</p>{notes}</div></li>'
        )
    return f"""<section class="list">
<header><h2><span>{number:02}</span>{escape(name)}</h2><p class="tally">{done} / {total}</p></header>
<progress value="{done}" max="{total}" aria-label="{escape(name)}の達成率"></progress>
<ul>{"".join(rows)}</ul>
</section>"""


PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>100 dreams</title>
<meta name="description" content="人生でやってみたいこと。{total}個のうち{done}個を達成。">
<link rel="canonical" href="{url}">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:title" content="100 dreams">
<meta property="og:description" content="人生でやってみたいこと。{total}個のうち{done}個を達成。">
<meta property="og:image" content="{url}og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="湖と山の上に、色とりどりの星の軌跡が円を描く夜空。100 dreams の文字。">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">
<style>
@font-face {{
  font-family: Inter; font-weight: 100 900; font-display: swap;
  src: url({assets}/fonts/inter-latin.woff2) format("woff2");
  unicode-range: U+0000-00FF, U+2000-206F;
}}
@font-face {{
  font-family: "JetBrains Mono"; font-weight: 500; font-display: swap;
  src: url({assets}/fonts/jetbrains-mono-latin.woff2) format("woff2");
  unicode-range: U+0000-00FF, U+2000-206F;
}}
:root {{
  color-scheme: dark;
  --night: #0b0f17; --card: #161d2e; --line: #243049;
  --text: #e6ebf5; --dim: #9aa6bf; --star: #b9c2ff;
}}
* {{ box-sizing: border-box; margin: 0; }}
body {{
  background: var(--night); color: var(--text); line-height: 1.6;
  font-family: Inter, "Hiragino Sans", "Noto Sans JP", "Yu Gothic", Meiryo, sans-serif;
}}
main, footer, .bar {{ max-width: 1080px; margin: 0 auto; padding: 0 20px; }}
.top {{ border-bottom: 1px solid var(--line); }}
.bar {{ display: flex; align-items: center; justify-content: space-between; min-height: 60px; }}
.bar a {{ color: var(--dim); font-size: .9rem; font-weight: 600; text-decoration: none; padding: 10px 0; }}
.bar a:hover {{ color: var(--text); }}
.bar .logo {{ color: var(--text); font-size: 1.2rem; font-weight: 800; letter-spacing: -.02em; }}
.logo span {{ color: var(--star); }}
.hero {{ position: relative; height: min(92vh, 860px); min-height: 520px; overflow: hidden; }}
.hero svg {{ display: block; width: 100%; height: 100%; fill: none; stroke-linecap: round; }}
.hit {{ stroke: transparent; stroke-width: 14; pointer-events: all; }}
.glow {{ stroke-width: 9; opacity: .16; }}
.line, .glow {{ stroke-dasharray: 1; animation: expose 3.5s cubic-bezier(.2, .6, .2, 1); }}
.dim .line {{ opacity: .5; }}
.mirror, .mirror use {{ pointer-events: none; }}
.trail.on .line {{ stroke: #fff; stroke-width: 5; opacity: 1; }}
.trail.on .glow {{ opacity: .5; }}
@keyframes expose {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
@media (prefers-reduced-motion: reduce) {{
  .line, .glow {{ animation: none; }}
  .photos img {{ transition: none; }}
}}
.title {{
  position: absolute; left: max(20px, calc(50% - 520px)); right: 20px; bottom: 20px;
  pointer-events: none;
}}
h1 {{ font-size: clamp(2.4rem, 7vw, 4.2rem); line-height: 1.1; font-weight: 800; letter-spacing: -.02em; }}
.title p {{ margin-top: 8px; }}
.title strong {{ color: var(--star); font-size: 1.35em; font-variant-numeric: tabular-nums; }}
.title .caption {{ color: var(--dim); font-size: .9rem; }}
.filter {{
  position: sticky; top: 0; z-index: 1; display: flex; gap: 8px;
  padding: 14px 0; margin-top: 16px; background: var(--night);
}}
.filter button {{
  font: inherit; font-size: .92rem; min-height: 44px; padding: 0 16px; cursor: pointer;
  color: var(--text); background: none; border: 1px solid var(--line); border-radius: 22px;
}}
.filter button:hover {{ border-color: var(--dim); }}
.filter button[aria-pressed="true"] {{
  background: var(--star); border-color: var(--star); color: var(--night); font-weight: 600;
}}
:focus-visible {{ outline: 2px solid var(--star); outline-offset: 3px; }}
.list:nth-of-type(3n+1) {{ --star: #38e1c4; }}
.list:nth-of-type(3n+2) {{ --star: #7c8cff; }}
.list:nth-of-type(3n) {{ --star: #f5c451; }}
section {{ padding: 48px 0 24px; }}
section header {{ display: flex; justify-content: space-between; align-items: baseline; }}
h2 {{ font-size: 1.8rem; font-weight: 800; }}
h2 span {{
  margin-right: 14px; color: var(--star); font: 500 1rem "JetBrains Mono", monospace;
}}
.tally {{ color: var(--dim); font: 500 1rem "JetBrains Mono", monospace; }}
.photos ul {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 20px; }}
.photos li {{
  position: relative; aspect-ratio: 4 / 5; overflow: hidden;
  border: 1px solid var(--line); border-radius: 14px; background: var(--card);
}}
.photos img {{ width: 100%; height: 100%; object-fit: cover; transition: transform .5s; }}
.photos li:hover img {{ transform: scale(1.05); }}
.photos p {{
  position: absolute; inset: auto 0 0; padding: 56px 14px 12px; font-weight: 600; line-height: 1.4;
  background: linear-gradient(transparent, rgb(11 15 23 / .92));
}}
.photos p span {{ display: block; font-size: .8rem; font-weight: 400; color: #c9d2e3; }}
progress {{
  appearance: none; -webkit-appearance: none; display: block; width: 100%; height: 4px;
  margin: 8px 0 16px; border: 0; background: var(--line);
}}
progress::-webkit-progress-bar {{ background: var(--line); }}
progress::-webkit-progress-value {{ background: var(--star); }}
progress::-moz-progress-bar {{ background: var(--star); }}
ul {{ list-style: none; padding: 0; }}
.list ul {{
  columns: 2; column-gap: 48px; padding: 16px 24px;
  background: var(--card); border: 1px solid var(--line); border-radius: 14px;
}}
.list li {{ display: flex; gap: 14px; padding: 9px 0; break-inside: avoid; }}
.list li > div {{ min-width: 0; overflow-wrap: anywhere; }}
.mark {{ flex: none; width: 11px; height: 11px; margin-top: .5em; border-radius: 50%; }}
.done .mark {{ background: var(--star); }}
.todo .mark {{ border: 1.5px solid #8291ae; }}
.todo {{ color: var(--dim); }}
.notes {{ font-size: .85rem; color: var(--dim); }}
.notes span {{ display: block; }}
[data-show="done"] .todo, [data-show="todo"] .done {{ display: none; }}
footer {{ padding-top: 24px; padding-bottom: 56px; }}
footer p {{ margin-top: 10px; font-size: .8rem; color: var(--dim); }}
a {{ color: var(--star); }}
@media (max-width: 640px) {{
  .list ul {{ columns: 1; padding: 10px 18px; }}
  .photos ul {{ grid-template-columns: repeat(2, 1fr); gap: 10px; }}
}}
</style>
</head>
<body>
<header class="top"><div class="bar">
<a class="logo" href="{profile}">denden<span>.</span></a><a href="{repo}">GitHub</a>
</div></header>
<div class="hero">
{sky}
<div class="title">
<h1>100 dreams</h1>
<p>人生でやってみたいこと。<strong>{done}</strong> / {total} 達成</p>
<p class="caption" id="caption">叶えた夢は明るく、これからの夢は淡く。</p>
</div>
</div>
<main>
{photos}
<div class="filter" role="group" aria-label="表示する項目">
<button type="button" data-filter="all" aria-pressed="true">すべて</button>
<button type="button" data-filter="done" aria-pressed="false">達成</button>
<button type="button" data-filter="todo" aria-pressed="false">これから</button>
</div>
<div id="lists" data-show="all">
{sections}
</div>
</main>
<footer>
<a href="{repo}">GitHubでリストを見る</a>
<p>景色は、パンゴン湖畔のメラク村（ラダック）から北を望む山並み。標高データから計算した稜線です。</p>
<p>Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.</p>
</footer>
<script>
const buttons = document.querySelectorAll("[data-filter]");
buttons.forEach((button) => button.addEventListener("click", () => {{
  document.getElementById("lists").dataset.show = button.dataset.filter;
  buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
}}));
const caption = document.getElementById("caption");
const legend = caption.textContent;
let current = null;
document.querySelector(".hero").addEventListener("pointerover", (event) => {{
  const star = event.target.closest("[data-name]");
  if (star === current) return;
  current?.classList.remove("on");
  star?.classList.add("on");
  current = star;
  caption.textContent = star
    ? star.dataset.name + (star.classList.contains("lit") ? "（達成）" : "（これから）")
    : legend;
}});
</script>
</body>
</html>
"""


def main():
    try:
        sections = parse((ROOT / "README.md").read_text(encoding="utf-8"))
    except ValueError as error:
        sys.exit(str(error))
    items = [item for _, section in sections for item in section]
    done, total = count(items)
    page = PAGE.format(
        done=done,
        total=total,
        sky=render_sky(items),
        sections="\n".join(
            render_section(number, *section) for number, section in enumerate(sections, 1)
        ),
        photos=render_photos(items),
        repo=REPO_URL,
        profile=PROFILE_URL,
        url=PAGE_URL,
        assets=ASSETS,
    )
    output = ROOT / "site" / "index.html"
    shutil.copytree(ROOT / "assets", output.parent, dirs_exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(f"{output.relative_to(ROOT)}: {done}/{total}")


if __name__ == "__main__":
    main()
