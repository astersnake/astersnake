#!/usr/bin/env python3
"""Draws the last year of contributions as the teeth of a sandworm.

Standard library only. The desert is pre-rendered (plates/), this adds what changes daily.
  GITHUB_TOKEN=... python shai-hulud/build.py <login>
  python shai-hulud/build.py <login> --data contributions.json
"""
import base64, json, math, os, random, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
QUERY = "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"

LOOKS = {
    "day": dict(root="#4a3b2e", mid="#b7a084", tip="#f3e6cf", today="#ffffff", type="#2b2119", type_low="#2b2119", sand="#e6d3b3",
                dust_o=.55, pit=(.45, .58, .80), void="#130d09", hole=.62, burst=.80, cloak="#1a1410", glow="#c98a4e", glow_o=(.04, .16), mote="#f0dfc2"),
    "night": dict(root="#2a2320", mid="#b07a4e", tip="#ffe2b4", today="#ffffff", type="#d9d6cf", type_low="#f4f1ea", sand="#8b9296",
                  dust_o=.34, pit=(.05, .45, .88), void="#080302", hole=.94, burst=.74, cloak="#040506", glow="#ff9440", glow_o=(.10, .50), mote="#ffbf7d"),
}

# Seconds. Quiet desert, tremor, the body breaks the surface, the mouth opens, the name; then it lives.
T_TREMOR, T_RISE, T_OPEN, T_NAME, T_LIVE = .9, 1.7, 4.3, 5.6, 8.0

# Every letter is built from the same stroke and the same quarter circle, on a 64 unit square.
GLYPHS = {
    "A": "M4 64V32A28 28 0 0 1 60 32V64M23 45H41",
    "S": "M60 4H18A14 14 0 0 0 18 32H46A14 14 0 0 1 46 60H4",
    "T": "M2 4H62M32 4V64",
    "E": "M62 4H32A28 28 0 0 0 32 60H62M36 32H58",
    "R": "M4 64V4H44A14 14 0 0 1 44 32H26M44 32A16 16 0 0 1 60 48V64",
    "N": "M4 64V32A28 28 0 0 1 60 32V64",
    "K": "M4 0V64M60 0A32 32 0 0 1 28 32A32 32 0 0 1 60 64M4 32H28",
}


def fetch(login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"l": login}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def days_of(payload):
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        sys.exit(f"GitHub did not return a calendar: {payload.get('errors')}")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]][-365:]


def data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def ring(maw, f):
    """Centre and radius of the gullet at depth f (0 lip, 1 throat), as the 3D camera saw it."""
    p = min(max(f, 0), 1) * (len(maw) - 1)
    i = min(int(p), len(maw) - 2)
    t, a, b = p - i, maw[i], maw[i + 1]
    m = lambda u, v: u + (v - u) * t
    return m(a["c"][0], b["c"][0]), m(a["c"][1], b["c"][1]), m(a["r"], b["r"])


def teeth(days, maw, groups=73):
    peak = max(c for _, c in days) or 1
    n, out = len(days), [[] for _ in range(groups)]
    for i, (_, count) in enumerate(days):
        if not count:
            continue  # a day off is a missing tooth
        a = -math.pi / 2 + 2 * math.pi * (i + .5) / n
        reach = .10 + .66 * (count / peak) ** .5
        half = math.pi * maw[0]["r"] / n * .98
        def at(f, w, lift):
            x, y, r = ring(maw, f)
            r *= lift
            return (x + r * math.cos(a) - w * math.sin(a), y + r * math.sin(a) + w * math.cos(a))
        l0, r0 = at(0, -half, 1.10), at(0, half, 1.10)
        l1, r1 = at(reach * .5, -half * .72, .97), at(reach * .5, half * .72, .97)
        tip = at(reach, 0, .93)
        q = lambda p: f"{p[0]:.1f} {p[1]:.1f}"
        d = f"M{q(l0)}Q{q(l1)} {q(tip)}Q{q(r1)} {q(r0)}z"
        out[i * groups // n].append((i == n - 1, d))
    return out


def svg(look, shape, days, total):
    c, meta = LOOKS[look], json.loads((HERE / f"plates/{look}-{shape}.json").read_text())
    W, H, maw, wide = meta["W"], meta["H"], meta["maw"], shape == "wide"
    rnd = random.Random(4)
    cx, cy, R = maw[0]["c"][0], maw[0]["c"][1], maw[0]["r"]
    tx, ty, _ = ring(maw, .62)
    hx, hy, hr = ring(maw, .74)
    plate = lambda n: data_uri(HERE / f"plates/{n}.webp", "image/webp")
    contact = f"M0 {-H}H{W}" + "".join(f"L{x} {y}" for x, y in reversed(meta["contact"])) + "z"
    front = f"M0 {H * 1.2:.0f}H{W}" + "".join(f"L{x} {y}" for x, y in reversed(meta["crest"])) + "z"
    sx, sy, sw_, sh = meta["sprite"]
    base = max(y for x, y in meta["contact"] if abs(x - cx) < R)

    # ---- the year, clockwise from the top; every group opens a beat after the previous one
    groups = teeth(days, maw)
    blades = ""
    for i, g in enumerate(groups):
        if not g:
            continue
        body = "".join(d for last, d in g if not last)
        last = "".join(f'<path class="today" d="{d}"/>' for is_last, d in g if is_last)
        blades += (f'<g class="open" style="animation-delay:{T_OPEN + i * .026:.2f}s"><g class="gulp" '
                   f'style="animation-delay:{T_LIVE + i * 1.5 / len(groups):.2f}s"><path d="{body}"/>{last}</g></g>')

    motes = ""
    for i in range(16 if wide else 11):
        a, far = rnd.uniform(0, 2 * math.pi), rnd.uniform(.5, 1.2) * R
        motes += (f'<circle class="mote" cx="{tx:.0f}" cy="{ty:.0f}" r="{rnd.uniform(.8, 1.8):.1f}" style="--x:{math.cos(a) * far + 50:.0f}px;'
                  f'--y:{math.sin(a) * far * .7 - 30:.0f}px;animation-duration:{rnd.uniform(7, 13):.1f}s;animation-delay:{T_LIVE + rnd.uniform(0, 9):.1f}s"/>')

    # ---- sand that keeps running off the lip
    falls = ""
    for i in range(46):
        a = rnd.uniform(-math.pi * .93, -math.pi * .07)
        x, y = cx + R * 1.07 * math.cos(a), cy + R * 1.07 * math.sin(a)
        drop = rnd.uniform(.25, .8) * R
        dur = rnd.uniform(1.1, 2.2)
        falls += (f'<path d="M{x:.0f} {y:.0f}q{rnd.uniform(3, 9):.0f} {drop * .4:.0f} {rnd.uniform(8, 16):.0f} {drop:.0f}" pathLength="100" stroke-width="{rnd.uniform(.7, 1.5):.1f}" '
                  f'style="animation-duration:{dur:.2f}s,{rnd.uniform(6, 11):.1f}s;animation-delay:{T_RISE + .5 + rnd.uniform(0, 1.6):.2f}s"/>')

    # ---- eruption: billows thrown up along the contact line, then a slow residue
    puff = [data_uri(HERE / f"plates/puff{k}-{look}.webp", "image/webp") for k in (0, 1)]
    burst, residue = "", ""
    for i in range(18):
        side = (0, -.3, .35, -.6, .65, .1, -.85, .9, -.15)[i % 9]
        x = cx + side * R * 1.45 + rnd.uniform(-20, 20)
        size = R * rnd.uniform(.75, 1.25)
        burst += (f'<g transform="translate({x:.0f} {base + 10:.0f})"><use class="burst" href="#u{i % 2}" width="{size:.0f}" height="{size:.0f}" x="{-size / 2:.0f}" y="{-size * .62:.0f}" '
                  f'style="--x:{side * R * .75 + 30:.0f}px;--y:{-R * rnd.uniform(.25, .95) * (1.15 - abs(side) * .6):.0f}px;--r:{rnd.uniform(-50, 50):.0f}deg;'
                  f'animation-delay:{T_RISE - .75 + i / 18 * 1.9 + rnd.uniform(0, .2):.2f}s;animation-duration:{rnd.uniform(3.4, 5.4):.1f}s"/></g>')
    for i in range(6):
        x = cx + (i - 2.5) / 2.5 * R * 1.25
        size = R * rnd.uniform(.8, 1.1)
        dur = rnd.uniform(11, 17)
        residue += (f'<g transform="translate({x:.0f} {base + 6:.0f})"><use class="residue" href="#u{i % 2}" width="{size:.0f}" height="{size:.0f}" x="{-size / 2:.0f}" y="{-size * .6:.0f}" '
                    f'style="animation-duration:{dur:.1f}s;animation-delay:{T_LIVE - 3 + i * 1.9:.1f}s"/></g>')

    # dust that never settles where the body dives back into the sand
    bank, low = "", dict(meta["contact"])
    tail = sx + sw_
    for i, t in enumerate((.52, .68, .82, .95)):
        x = min(cx + (tail - cx) * t, W)
        y, size = low[int(x // 4 * 4)], R * (1.05 - .12 * i)
        bank += f'<use href="#u{i % 2}" x="{x - size:.0f}" y="{y - size * .30:.0f}" width="{size * 2:.0f}" height="{size * .62:.0f}" opacity="{c["burst"] * .8:.2f}"/>'

    # ---- name: thin, wide, assembled outward from the animal
    if wide:
        size, gap, ly, sw, edge = 50, 40, cy - R * .80, 5.2, 66
        w = 5 * size + 4 * gap
        spots = [(ch, edge + i * (size + gap), 4 - i) for i, ch in enumerate("ASTER")]
        spots += [(ch, W - edge - w + i * (size + gap), i) for i, ch in enumerate("SNAKE")]
    else:
        size, gap, sw = 52, 26, 5.6
        ly, w = H - 150, 10 * size + 9 * gap
        spots = [(ch, (W - w) / 2 + i * (size + gap), abs(i - 4.5) - .5) for i, ch in enumerate("ASTERSNAKE")]
    k = size / 64
    title = "".join(f'<g transform="translate({x:.1f} {ly:.1f}) scale({k:.4f})"><path class="letter" pathLength="100" style="animation-delay:{T_NAME + order * .16:.2f}s" d="{GLYPHS[ch]}"/></g>'
                    for ch, x, order in spots)

    # ---- the one who called it, and the thumper
    fx, fy = meta["fig"]
    k = (fy - meta["figtop"][1]) / 100
    cloak = ["M-12 -74C-17 -52 -20 -24 -21 0H17C28 -5 44 -3 58 -13C42 -18 30 -34 23 -48C19 -58 16 -68 12 -74z",
             "M-12 -74C-17 -52 -20 -24 -21 0H17C30 -2 46 -12 62 -9C46 -21 33 -31 24 -46C19 -57 16 -68 12 -74z",
             "M-12 -74C-17 -52 -19 -24 -20 0H17C28 -8 42 2 55 -5C42 -13 30 -34 23 -49C19 -58 16 -68 12 -74z"]
    figure = f'''<g transform="translate({fx:.1f} {fy + 1:.1f}) scale({k:.3f})"><g class="brace">
<path fill="{c['cloak']}" d="{cloak[0]}"><animate attributeName="d" dur="2.3s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.35;.7;1" keySplines=".45 0 .55 1;.45 0 .55 1;.45 0 .55 1" values="{';'.join(cloak + cloak[:1])}"/></path>
<circle cy="-85" r="14" fill="{c['cloak']}"/></g>
<g transform="translate(-92 9)" fill="{c['cloak']}"><path d="M-2.5 0V-50H2.5V0z"/><path d="M-9 -4H9V0H-9z"/><path class="thump" d="M-7 -62H7V-44H-7z"/></g></g>'''

    dust, dy = data_uri(HERE / f"plates/dust-{look}.webp", "image/webp"), meta["crest"][len(meta["crest"]) // 2][1]
    strip = lambda y, h, cls, o: (f'<g opacity="{o:.2f}"><g class="{cls}">' + "".join(
        f'<use href="#dust" transform="translate({x} {y:.0f}) scale(1 {h / 100:.2f})"/>' for x in (0, W)) + "</g></g>")

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Astersnake">
<style>
.shake{{animation:shake {T_OPEN - T_TREMOR:.1f}s linear {T_TREMOR}s backwards}}
.shadow{{animation:fade 1.1s ease-in-out {T_RISE - .55:.2f}s backwards}}
.before{{visibility:hidden;animation:hold {T_RISE + 1:.1f}s backwards}}
.rise{{transform-origin:{cx:.0f}px {base:.0f}px;animation:rise 4.4s {T_RISE}s backwards}}
.sway{{transform-origin:{cx:.0f}px {base:.0f}px;animation:sway 13s ease-in-out {T_LIVE}s infinite}}
.lip{{transform-origin:{cx:.0f}px {cy:.0f}px;animation:lip 7s ease-in-out {T_LIVE - .4}s infinite}}
.open,.gulp{{transform-origin:{tx:.0f}px {ty:.0f}px}}
.open{{animation:open 1.5s cubic-bezier(.16,1,.3,1) backwards}}
.gulp{{animation:gulp 7s ease-in-out infinite}}
.today{{fill:{c['today']}}}
.mote{{fill:{c['mote']};opacity:0;animation:mote 9s cubic-bezier(.2,.6,.4,1) infinite}}
.glow{{animation:glow 7s ease-in-out {T_LIVE}s infinite}}
.falls path{{fill:none;stroke:{c['sand']};stroke-linecap:round;stroke-dasharray:46 100;stroke-dashoffset:47;animation:fall 1.6s cubic-bezier(.5,0,.9,.6) infinite,ebb 8s ease-in-out infinite}}
.burst{{visibility:hidden;animation:burst 4s cubic-bezier(.1,.7,.3,1)}}
.residue{{opacity:0;animation:residue 13s linear infinite}}
.near{{animation:blow 17s linear infinite}}.farther{{animation:blow 41s linear infinite}}
.dolly{{transform-origin:{cx:.0f}px {H}px;animation:dolly 26s ease-in-out {T_LIVE}s infinite alternate}}
.dolly2{{transform-origin:{cx:.0f}px {base:.0f}px;animation:dolly2 26s ease-in-out {T_LIVE}s infinite alternate}}
.brace{{animation:brace 3.6s ease-out {T_RISE + .3}s backwards}}
.thump{{animation:thump 1.6s infinite}}
.letter{{stroke-dasharray:100;animation:draw 1.9s cubic-bezier(.6,0,.2,1) backwards}}
@keyframes shake{{0%,100%{{transform:none}}8%{{transform:translate(.6px,-.6px)}}16%{{transform:translate(-.8px,.8px)}}24%{{transform:translate(1.4px,1px)}}32%{{transform:translate(-2px,-1.4px)}}40%{{transform:translate(2.4px,1.8px)}}48%{{transform:translate(-2.6px,1.4px)}}56%{{transform:translate(2.2px,-2px)}}64%{{transform:translate(-1.8px,1.6px)}}72%{{transform:translate(1.4px,-1px)}}80%{{transform:translate(-.9px,.8px)}}90%{{transform:translate(.5px,-.4px)}}}}
@keyframes hold{{0%,100%{{visibility:visible}}}}
@keyframes fade{{from{{opacity:0}}}}
@keyframes rise{{0%{{transform:translateY({R * 2.7:.0f}px) rotate(-5deg);animation-timing-function:cubic-bezier(.3,0,.5,1)}}34%{{transform:translateY({R * 1.45:.0f}px) rotate(-3.5deg);animation-timing-function:cubic-bezier(.35,0,.15,1)}}100%{{transform:none}}}}
@keyframes sway{{0%,100%{{transform:none}}30%{{transform:rotate(-.55deg) scale(1.006)}}68%{{transform:rotate(.45deg) scale(1.012)}}}}
@keyframes lip{{0%,46%,100%{{transform:none}}20%{{transform:scale(1.022)}}}}
@keyframes open{{from{{transform:scale(1.75) rotate(-9deg);opacity:0}}}}
@keyframes gulp{{0%,44%,100%{{transform:none}}18%{{transform:scale(.87) rotate(2.4deg)}}}}
@keyframes mote{{0%{{transform:none;opacity:0}}18%{{opacity:.8}}100%{{transform:translate(var(--x),var(--y));opacity:0}}}}
@keyframes glow{{0%,46%,100%{{opacity:{c['glow_o'][0]}}}22%{{opacity:{c['glow_o'][1]}}}}}
@keyframes fall{{from{{stroke-dashoffset:47}}to{{stroke-dashoffset:-100}}}}
@keyframes ebb{{0%,100%{{opacity:.34}}50%{{opacity:.05}}}}
@keyframes burst{{0%{{visibility:visible;transform:scale(.15);opacity:0}}12%{{opacity:{c['burst']}}}45%{{opacity:{c['burst'] * .8:.2f}}}100%{{transform:translate(var(--x),var(--y)) scale(1.9) rotate(var(--r));opacity:0;visibility:visible}}}}
@keyframes residue{{0%{{transform:translateX(-30px) scale(.9);opacity:0}}30%{{opacity:{c['burst'] * .30:.2f}}}100%{{transform:translate(150px,-26px) scale(1.5);opacity:0}}}}
@keyframes blow{{from{{transform:translateX(-{W}px)}}}}
@keyframes dolly{{to{{transform:scale(1.045)}}}}
@keyframes dolly2{{to{{transform:scale(1.018)}}}}
@keyframes brace{{0%,100%{{transform:none}}18%{{transform:rotate(-9deg)}}60%{{transform:rotate(-5deg)}}}}
@keyframes thump{{0%,100%{{transform:translateY(-9px);animation-timing-function:cubic-bezier(.7,0,1,.5)}}16%{{transform:translateY(7px);animation-timing-function:cubic-bezier(.3,0,.3,1)}}}}
@keyframes draw{{0%{{stroke-dashoffset:100;opacity:0}}12%{{opacity:1}}100%{{stroke-dashoffset:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.falls{{display:none}}}}
</style>
<defs>
<radialGradient id="t" gradientUnits="userSpaceOnUse" cx="{tx:.0f}" cy="{ty:.0f}" r="{R * 1.22:.0f}"><stop offset=".12" stop-color="{c['tip']}"/><stop offset=".55" stop-color="{c['mid']}"/><stop offset=".95" stop-color="{c['root']}"/></radialGradient>
<radialGradient id="h"><stop offset=".42" stop-color="{c['void']}" stop-opacity="{c['hole']}"/><stop offset=".72" stop-color="{c['void']}" stop-opacity="{c['hole'] * .62:.2f}"/><stop offset="1" stop-color="{c['void']}" stop-opacity="0"/></radialGradient>
<radialGradient id="g"><stop stop-color="{c['glow']}"/><stop offset="1" stop-color="{c['glow']}" stop-opacity="0"/></radialGradient>
<radialGradient id="p" gradientUnits="userSpaceOnUse" cx="{tx:.0f}" cy="{ty:.0f}" r="{R * 1.25:.0f}"><stop offset=".05" stop-color="{c['void']}" stop-opacity="{c['pit'][0]}"/><stop offset=".45" stop-color="{c['void']}" stop-opacity="{c['pit'][1]}"/><stop offset=".9" stop-color="{c['void']}" stop-opacity="{c['pit'][2]}"/></radialGradient>
<radialGradient id="e" gradientUnits="userSpaceOnUse" cx="{cx:.1f}" cy="{cy:.1f}" r="{R * 1.04:.1f}"><stop offset=".78" stop-color="#fff"/><stop offset=".92" stop-color="#777"/><stop offset="1" stop-color="#000"/></radialGradient>
<mask id="lip" maskUnits="userSpaceOnUse" x="{cx - R * 1.1:.0f}" y="{cy - R * 1.1:.0f}" width="{R * 2.2:.0f}" height="{R * 2.2:.0f}"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R * 1.04:.1f}" fill="url(#e)"/></mask>
<clipPath id="sand"><path d="{contact}"/></clipPath>
<clipPath id="front"><path d="{front}"/></clipPath>
<clipPath id="head"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{meta['outer'] * 1.10:.1f}"/></clipPath>
<symbol id="u0" viewBox="0 0 1 1" preserveAspectRatio="none"><image preserveAspectRatio="none" width="1" height="1" href="{puff[0]}"/></symbol><symbol id="u1" viewBox="0 0 1 1" preserveAspectRatio="none"><image preserveAspectRatio="none" width="1" height="1" href="{puff[1]}"/></symbol>
<image id="dust" width="{W + 1}" height="100" preserveAspectRatio="none" href="{dust}"/>
<image id="S" width="{W}" height="{H}" href="{plate(f'{look}-{shape}-S')}"/>
<image id="W" x="{sx}" y="{sy}" width="{sw_}" height="{sh}" preserveAspectRatio="none" href="{plate(f'{look}-{shape}-W')}"/>
</defs>
<g class="shake">
<image class="before" width="{W}" height="{H}" href="{plate(f'{look}-{shape}-E')}"/>
<use class="shadow" href="#S"/>
<g class="dolly2"><g clip-path="url(#sand)"><g class="rise"><g class="sway">
<use href="#W"/>
<g class="lip"><use href="#W" clip-path="url(#head)"/>
<g mask="url(#lip)"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R * 1.04:.1f}" fill="url(#p)"/><circle class="glow" cx="{hx:.0f}" cy="{hy:.0f}" r="{R * .8:.0f}" fill="url(#g)" opacity="{c['glow_o'][0]}"/><ellipse cx="{hx + hr * .25:.0f}" cy="{hy:.0f}" rx="{hr * 1.55:.0f}" ry="{hr * 1.62:.0f}" fill="url(#h)"/><g fill="url(#t)">{blades}</g></g></g>
<g class="falls">{falls}</g></g></g>
{motes}</g>
<g class="shadow">{bank}</g>{burst}{residue}</g>
{strip(dy - H * .13, H * .16, "farther", c['dust_o'] * .6)}
<g class="dolly"><g clip-path="url(#front)"><use class="shadow" href="#S"/></g>
{strip(dy - H * .05, H * .12, "near", c['dust_o'])}
{figure}</g>
</g>
<g fill="none" stroke="{c['type'] if wide else c['type_low']}" stroke-width="{sw / (size / 64):.2f}">{title}</g>
</svg>'''


def main():
    login = sys.argv[1]
    payload = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text()) if "--data" in sys.argv else fetch(login)
    days = days_of(payload)
    total = sum(c for _, c in days)
    for look in LOOKS:
        for shape in ("wide", "tall"):
            if (HERE / f"plates/{look}-{shape}-W.webp").exists():
                (ROOT / "assets").mkdir(exist_ok=True)
                (ROOT / f"assets/{look}-{shape}.svg").write_text(svg(look, shape, days, total))
    best = max(days, key=lambda d: d[1])
    alt = (f"Astersnake: a sandworm rises from the desert. Each of its teeth is one day of the last year, longer when there were more "
           f"contributions. {total:,} in total, {best[1]:,} on the busiest day ({best[0]}).")
    block = f'''<!-- shai-hulud:start -->
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/night-tall.svg">
  <source media="(max-width: 600px)" srcset="assets/day-tall.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/night-wide.svg">
  <img src="assets/day-wide.svg" width="100%" alt="{alt}">
</picture>
<!-- shai-hulud:end -->'''
    readme = ROOT / "README.md"
    old = readme.read_text() if readme.exists() else ""
    pat = re.compile(r"<!-- shai-hulud:start -->.*?<!-- shai-hulud:end -->", re.S)
    readme.write_text(pat.sub(lambda _: block, old) if pat.search(old) else block + "\n" + old)
    print(f"{len(days)} days, {total:,} contributions, longest tooth {best}")


if __name__ == "__main__":
    main()
