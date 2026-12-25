#!/usr/bin/env python3
"""A helmet television and a split-flap board that show a year of GitHub contributions.

Standard library only. The set is pre-rendered (plates/), this adds what changes daily.
  GITHUB_TOKEN=... python retro/build.py <login>
  python retro/build.py <login> --data contributions.json
"""
import base64, json, math, os, random, re, sys, urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
QUERY = "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"
GLYPHS = json.loads((HERE / "plates/glyphs.json").read_text())

LOOKS = {
    "day": dict(card=("#2b2422", "#1d1817"), hinge="#0b0909", ink="#f6ead2", value="#f7c64f", beam="#c9fff4", halo="#3fd8c4", tube=("#123a38", "#071413"), dark=0, key="#ffd76a"),
    "night": dict(card=("#211b22", "#151118"), hinge="#050406", ink="#efe2cd", value="#ffc650", beam="#d6fff7", halo="#36e0cb", tube=("#0f4a47", "#041110"), dark=.5, key="#ffc94d"),
}

# Seconds. The tube warms up, the bars climb, the board spells itself out.
T_ON, T_BARS, T_BOARD = .5, 1.5, 1.1
PAGE = 9.0      # how long the board holds a page
FLIP = .085     # one flap
START = {"A": T_BOARD + PAGE, "B": T_BOARD + PAGE + .6}  # when each channel first changes over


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


def stats_of(days):
    counts = [c for _, c in days]
    run = counts[:-1] if counts[-1] == 0 else counts  # today is not over yet
    streak = next((i for i, c in enumerate(reversed(run)) if c == 0), len(run))
    top = max(days, key=lambda d: d[1])
    return dict(today=counts[-1], week=sum(counts[-7:]), streak=streak, year=sum(counts), record=top[1], when=date.fromisoformat(top[0]))


def line(label, value):
    value = str(value)
    return label + value.rjust(10 - len(label)) if len(label) + len(value) <= 10 else value.rjust(10)


def pages(login, s):
    month = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()[s["when"].month - 1]
    name = login.upper()[:10].center(10)
    return ([name, line("TODAY", s["today"]), line("WEEK", s["week"]), line("YEAR", s["year"])],
            [name, line("STREAK", s["streak"]), line("RECORD", s["record"]), line("ON", f"{s['when'].day} {month}")])


def board(meta, first, second, rnd):
    x0, y0, pw, ph = meta["grid"]
    w, h = pw - 4.6, ph - 7
    out = ""
    for r in range(4):
        for c in range(10):
            a, b = first[r][c], second[r][c]
            x, y = x0 + c * pw + pw / 2, y0 + r * ph + ph / 2 - 2
            tone = lambda page: "v" if r and c >= len(page[r].split()[0]) else "k"
            ta, tb = tone(first), tone(second)
            start = T_BOARD + r * .22 + c * .075 + rnd.uniform(0, .05)
            spins = rnd.randint(4, 8)
            glyph = lambda ch, how, t, tone=ta: f'<use href="#{ch}" class="{tone} {how}" style="animation-delay:{t:.2f}s"/>' if ch.strip() else ""
            pool = [ch for ch in GLYPHS if ch not in (a, b)]
            body = ""
            for i in range(spins):  # it hunts through the reel before it lands
                body += glyph(rnd.choice(pool), "once", start + i * FLIP)
            land = start + spins * FLIP
            if a == b:
                body += glyph(a, "stay", land)
                flaps = f'<path class="flap" style="animation-delay:{start:.2f}s;animation-iteration-count:{spins + 1}" d="M{-w / 2:.1f} {-h / 2:.1f}h{w:.1f}v{h / 2:.1f}h{-w:.1f}z"/>'
            else:
                turn = T_BOARD + PAGE + r * .16 + c * .05
                hunt = rnd.randint(2, 4)
                for i in range(hunt):
                    body += glyph(rnd.choice(pool), "blip", turn + i * FLIP, tb)
                    body += glyph(rnd.choice(pool), "blip", turn + PAGE + i * FLIP)
                body += glyph(a, "first", land) + glyph(a, "hold", turn + PAGE + hunt * FLIP) + glyph(b, "hold", turn + hunt * FLIP, tb)
                flaps = (f'<path class="flap" style="animation-delay:{start:.2f}s;animation-iteration-count:{spins + 1}" d="M{-w / 2:.1f} {-h / 2:.1f}h{w:.1f}v{h / 2:.1f}h{-w:.1f}z"/>'
                         f'<path class="turn" style="animation-delay:{turn:.2f}s" d="M{-w / 2:.1f} {-h / 2:.1f}h{w:.1f}v{h / 2:.1f}h{-w:.1f}z"/>')
                body = body.replace('first" style="animation-delay:', f'first" style="animation-duration:{turn - land:.2f}s;animation-delay:')
            out += (f'<g transform="translate({x:.1f} {y:.1f})"><use href="#card"/>{body}{flaps}<use href="#hinge"/></g>')
    card = (f'<g id="card"><rect x="{-w / 2:.1f}" y="{-h / 2:.1f}" width="{w:.1f}" height="{h / 2:.1f}" rx="4" fill="url(#up)"/>'
            f'<rect x="{-w / 2:.1f}" y="0" width="{w:.1f}" height="{h / 2:.1f}" rx="4" fill="url(#low)"/></g>'
            f'<g id="hinge"><path d="M{-w / 2:.1f} 0h{w:.1f}" class="gap"/><path d="M{-w / 2 - .5:.1f} -7h4v14h-4zM{w / 2 + .5:.1f} -7h-4v14h4z" class="pin"/></g>')
    k = (h * .60) / 100
    kx = min(k, (w * .84) / 84)
    defs = card + "".join(f'<path id="{ch}" transform="scale({kx:.3f} {k:.3f})" d="{d}"/>' for ch, d in GLYPHS.items())
    return defs, out


def chart(values, mark, labels, name, w, h, size):
    """Bars on a common baseline at y=0, true to scale. `mark` is the one the board is talking about."""
    peak, n = max(values) or 1, len(values)
    step = w / n
    bar = step * (.70 if n < 20 else .72)
    out = f'<path class="base {name}t" d="M{-w / 2:.1f} 3h{w:.1f}"/>'
    for i, v in enumerate(values):
        x, now = -w / 2 + step * (i + .5), " hot" if i == mark else ""
        if v:
            out += (f'<g class="{name}" style="animation-delay:{{{name}}}s"><rect class="bar{now}" x="{x - bar / 2:.1f}" y="{-max(v / peak * h, 3):.1f}" '
                    f'width="{bar:.1f}" height="{max(v / peak * h, 3):.1f}"/></g>').replace(f"{{{name}}}", f"{START[name] + i * .5 / n:.2f}")
        if labels[i]:
            out += f'<g class="{name}t">{word(labels[i], x, 12 + size * .5, size, "lab" + now)}</g>'
    return out


def word(text, x, y, size, cls):
    """Centred line of lettering, `size` is the cap height."""
    k, gap = size / 100, size * .88
    x -= gap * (len(text) - 1) / 2
    return "".join(f'<path class="{cls}" transform="translate({x + i * gap:.1f} {y:.1f}) scale({k:.3f})" d="{GLYPHS[ch]}"/>' for i, ch in enumerate(text) if ch != " ")


def channels(days, stats, w, h, size):
    """One: the last twelve months. Two: every day of the month that holds the record."""
    months = {}
    for d, c in days:
        months[d[:7]] = months.get(d[:7], 0) + c
    last = sorted(months)[-12:]
    one = chart([months[m] for m in last], 11, ["JFMAMJJASOND"[int(m[5:]) - 1] for m in last], "A", w, h, size)
    when = stats["when"]
    month = [c for d, c in days if d[:7] == when.isoformat()[:7]]
    first = int(next(d for d, _ in days if d[:7] == when.isoformat()[:7])[8:])
    at = when.day - first
    ticks = [str(i + first) if i == at or (i in (0, len(month) - 1) and abs(i - at) > 3) else "" for i in range(len(month))]
    two = chart(month, at, ticks, "B", w, h, size)
    return one, two


def svg(look, shape, login, days, stats):
    c = LOOKS[look]
    meta = json.loads((HERE / f"plates/{look}-{shape}.json").read_text())
    W, H, rnd = meta["W"], meta["H"], random.Random(11)
    (sx0, sy0), (sx1, sy1) = meta["screen"]
    cx, cy, sw, sh = (sx0 + sx1) / 2, (sy0 + sy1) / 2, sx1 - sx0, sy1 - sy0
    plate = "data:image/webp;base64," + base64.b64encode((HERE / f"plates/{look}-{shape}.webp").read_bytes()).decode()
    defs, flaps = board(meta, *pages(login, stats), rnd)
    one, two = channels(days, stats, sw * .83, sh * .58, sh * .062)
    s = lambda v, e: math.copysign(abs(v) ** e, v)
    glass = "M" + "L".join(f"{cx + sw / 2 * s(math.cos(a), .5):.1f} {cy + sh / 2 * s(math.sin(a), .5):.1f}" for a in (2 * math.pi * i / 96 for i in range(96))) + "z"
    keys = "".join(f'<g transform="translate({x} {y})"><circle class="key ch{i}" r="{26 if shape == "wide" else 28}" fill="url(#lit)"/></g>' for i, (x, y) in enumerate(meta["keys"][:2]))
    night = f'<rect class="off" x="{cx - sw * 1.4:.0f}" y="{cy - sh * 1.4:.0f}" width="{sw * 2.8:.0f}" height="{sh * 2.8:.0f}" fill="url(#shade)"/>' if c["dark"] else ""

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{login}">
<style>
.k{{fill:{c['ink']}}}.v{{fill:{c['value']}}}
.gap{{stroke:{c['hinge']};stroke-width:2.4}}.pin{{fill:{c['hinge']}}}
.once,.blip,.hold,.first{{visibility:hidden}}
.once{{animation:show {FLIP}s step-end}}
.stay{{animation:await .01s step-end backwards}}
.first{{animation:show 1s linear}}
.blip{{animation:blip {PAGE * 2}s step-end infinite}}
.hold{{animation:hold {PAGE * 2}s step-end infinite}}
.flap,.turn{{fill:{c['card'][0]};transform:scaleY(0)}}
.flap{{animation:flap {FLIP}s cubic-bezier(.5,0,.9,.6)}}
.turn{{animation:turn {PAGE}s linear infinite}}
.bar,.lab{{fill:{c['beam']}}}.bar.hot,.lab.hot{{fill:{c['value']}}}
.base{{stroke:{c['halo']};stroke-width:2;opacity:.8}}
.climb{{animation:climb 1.3s cubic-bezier(.2,.9,.2,1) {T_BARS}s backwards}}
.A{{animation:one {PAGE * 2}s infinite}}.At{{animation:onetext {PAGE * 2}s {START['A']}s infinite}}
.B{{transform:scaleY(0);animation:two {PAGE * 2}s infinite}}.Bt{{opacity:0;animation:twotext {PAGE * 2}s {START['A']}s infinite}}
.tube{{transform-origin:{cx:.0f}px {cy:.0f}px;animation:warm .75s {T_ON}s backwards}}
.flash{{opacity:0;animation:flash .9s ease-out {T_ON}s}}
.roll{{animation:roll 11s linear {T_BARS + 2}s infinite backwards}}
.off{{opacity:0;animation:off 1.2s ease-in {T_ON}s backwards}}
.ch0{{animation:lit .3s steps(2) {T_BARS}s backwards,onetext {PAGE * 2}s {START['A']}s infinite}}.ch1{{opacity:0;animation:twotext {PAGE * 2}s {START['A']}s infinite}}
@keyframes show{{0%,100%{{visibility:visible}}}}
@keyframes await{{from{{visibility:hidden}}}}
@keyframes blip{{0%{{visibility:visible}}{FLIP / PAGE * 50:.3f}%,100%{{visibility:hidden}}}}
@keyframes hold{{0%{{visibility:visible}}50%,100%{{visibility:hidden}}}}
@keyframes flap{{from{{transform:none}}to{{transform:scaleY(0)}}}}
@keyframes turn{{0%,{FLIP / PAGE * 100:.2f}%,{FLIP / PAGE * 200:.2f}%,{FLIP / PAGE * 300:.2f}%{{transform:none}}{FLIP / PAGE * 98:.2f}%,{FLIP / PAGE * 198:.2f}%,{FLIP / PAGE * 298:.2f}%,{FLIP / PAGE * 400:.2f}%,100%{{transform:scaleY(0)}}}}
@keyframes climb{{from{{transform:scaleY(0)}}}}
@keyframes one{{0%{{transform:none;animation-timing-function:cubic-bezier(.6,0,.9,.4)}}2%,50%{{transform:scaleY(0);animation-timing-function:cubic-bezier(.2,.9,.2,1)}}55%,100%{{transform:none}}}}
@keyframes two{{0%{{transform:scaleY(0);animation-timing-function:cubic-bezier(.2,.9,.2,1)}}5%,46%{{transform:none;animation-timing-function:cubic-bezier(.6,0,.9,.4)}}48%,100%{{transform:scaleY(0)}}}}
@keyframes onetext{{0%{{opacity:1}}1%,50%{{opacity:0}}51%,100%{{opacity:1}}}}
@keyframes twotext{{0%,1%{{opacity:0}}2.5%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
@keyframes warm{{0%{{transform:scale(.02,.004)}}35%{{transform:scale(1,.006)}}100%{{transform:none}}}}
@keyframes flash{{0%,40%{{opacity:1}}100%{{opacity:0}}}}
@keyframes roll{{0%{{transform:translateY({-sh * .7:.0f}px)}}45%,100%{{transform:translateY({sh * 1.1:.0f}px)}}}}
@keyframes off{{from{{opacity:{c['dark']}}}}}
@keyframes lit{{from{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.first{{visibility:visible!important}}}}
</style>
<defs>
<linearGradient id="up" x2="0" y2="1"><stop stop-color="{c['card'][0]}"/><stop offset="1" stop-color="{c['card'][1]}"/></linearGradient>
<linearGradient id="low" x2="0" y2="1"><stop stop-color="{c['card'][0]}"/><stop offset=".25" stop-color="{c['card'][0]}"/><stop offset="1" stop-color="{c['card'][1]}"/></linearGradient>
<radialGradient id="tube" gradientUnits="userSpaceOnUse" cx="{cx:.0f}" cy="{cy:.0f}" r="{sw * .56:.0f}"><stop stop-color="{c['tube'][0]}"/><stop offset="1" stop-color="{c['tube'][1]}"/></radialGradient>
<pattern id="lines" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M0 0h9v2.2h-9z" fill="{c['tube'][1]}"/></pattern>
<radialGradient id="air"><stop stop-color="{c['halo']}" stop-opacity=".30"/><stop offset="1" stop-color="{c['halo']}" stop-opacity="0"/></radialGradient>
<radialGradient id="edge" gradientUnits="userSpaceOnUse" cx="{cx:.0f}" cy="{cy:.0f}" r="{sw * .62:.0f}"><stop offset=".62" stop-opacity="0"/><stop offset="1" stop-opacity=".7"/></radialGradient>
<radialGradient id="lit"><stop stop-color="#fff6d8"/><stop offset=".35" stop-color="{c['key']}"/><stop offset=".55" stop-color="{c['key']}" stop-opacity=".45"/><stop offset="1" stop-color="{c['key']}" stop-opacity="0"/></radialGradient>
<radialGradient id="shade"><stop offset=".4"/><stop offset="1" stop-opacity="0"/></radialGradient>
<linearGradient id="band" x2="0" y2="1"><stop stop-color="{c['beam']}" stop-opacity="0"/><stop offset=".85" stop-color="{c['beam']}" stop-opacity=".09"/><stop offset="1" stop-color="{c['beam']}" stop-opacity="0"/></linearGradient>
<linearGradient id="shine" x2=".55" y2="1"><stop stop-color="#fff" stop-opacity=".22"/><stop offset=".38" stop-color="#fff" stop-opacity=".05"/><stop offset=".40" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="glass"><path d="{glass}"/></clipPath>
{defs}
</defs>
<image width="{W}" height="{H}" href="{plate}"/>
{night}{flaps}
<g clip-path="url(#glass)"><g class="tube"><path d="{glass}" fill="url(#tube)"/>
<ellipse cx="{cx:.0f}" cy="{cy + sh * .1:.0f}" rx="{sw * .5:.0f}" ry="{sh * .5:.0f}" fill="url(#air)"/>
<g transform="translate({cx:.1f} {cy + sh * .28:.1f})"><g class="climb">{one}</g>{two}<rect x="{-sw / 2:.0f}" y="{-sh * .8:.0f}" width="{sw:.0f}" height="{sh * .8:.0f}" fill="url(#lines)"/></g>
<rect class="roll" x="{sx0:.0f}" y="{sy0:.0f}" width="{sw:.0f}" height="{sh * .5:.0f}" fill="url(#band)"/><path class="flash" d="{glass}" fill="{c['beam']}"/></g>
<path d="{glass}" fill="url(#edge)"/><path d="{glass}" fill="url(#shine)"/></g>
{keys}
</svg>'''


def main():
    login = sys.argv[1]
    payload = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text()) if "--data" in sys.argv else fetch(login)
    days = days_of(payload)
    stats = stats_of(days)
    (ROOT / "assets").mkdir(exist_ok=True)
    for look in LOOKS:
        for shape in ("wide", "tall"):
            if (HERE / f"plates/{look}-{shape}.webp").exists():
                (ROOT / f"assets/{look}-{shape}.svg").write_text(svg(look, shape, login, days, stats))
    alt = (f"{login} in the last year: {stats['year']:,} contributions, {stats['week']:,} in the last 7 days, {stats['today']:,} today. "
           f"Streak of {stats['streak']} days. Record of {stats['record']:,} on {stats['when']:%-d %B %Y}.")
    block = f'''<!-- retro:start -->
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/night-tall.svg">
  <source media="(max-width: 600px)" srcset="assets/day-tall.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/night-wide.svg">
  <img src="assets/day-wide.svg" width="100%" alt="{alt}">
</picture>
<!-- retro:end -->'''
    readme = ROOT / "README.md"
    old = readme.read_text() if readme.exists() else ""
    pat = re.compile(r"<!-- retro:start -->.*?<!-- retro:end -->", re.S)
    readme.write_text(pat.sub(lambda _: block, old) if pat.search(old) else block + "\n" + old)
    print(stats, *pages(login, stats), sep="\n")


if __name__ == "__main__":
    main()
