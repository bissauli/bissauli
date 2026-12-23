"""Prints the live GitHub numbers onto the paper in stats/base.webp and saves it as
assets/stats-2.webp and stats-3.webp, two tiles so each part is its own link in the README.

Runs once a day from .github/workflows/stats.yml. By hand, from the repo root:  python stats/update.py
If GitHub cannot be read, it stops with an error and leaves the last good picture in place.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

USER = 'bissauli'
NOT_MINE = {'GAP'}          # files GitHub mistakes for another language
WEEKS = 26
HERE = Path(__file__).parent
OUT = HERE.parent / 'assets'
CUTS = (548, 1204, 1681)    # the chart and the languages; Cathy's frame, left of them, never changes
INK, SOFT, HAIR = (34, 32, 34), (104, 90, 76), (206, 192, 166)
BRICK, TRACK = (190, 66, 34), (232, 206, 184)
K = 200                     # layer pixels per scene unit


def get(url):
    h = {'User-Agent': 'profile-stats'}
    if 'api.github.com' in url and os.environ.get('GITHUB_TOKEN'):
        h['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
        return r.read().decode('utf8')


def fetch():
    page = get(f'https://github.com/users/{USER}/contributions')
    days = {}
    for td in re.findall(r'<td[^>]*data-date[^>]*>', page):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', td))
        days[a['id']] = [a['data-date'], int(a['data-ix']), 0]
    for i, n in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>\s*(\d+) contributions?', page):
        days[i][2] = int(n)
    m = re.search(r'([\d,]+)\s+contributions?\s+in the last year', page)
    if not days or not m:
        sys.exit('The contributions page changed; picture not updated.')
    week = {}
    for d, ix, n in days.values():
        w = week.setdefault(ix, [d, 0])
        w[0], w[1] = min(w[0], d), w[1] + n
    repos = [r for r in json.loads(get(f'https://api.github.com/users/{USER}/repos?per_page=100')) if not r['fork']]
    code = {}
    for r in repos:
        for k, v in json.loads(get(r['languages_url'])).items():
            if k not in NOT_MINE:
                code[k] = code.get(k, 0) + v
    top = sorted(code.items(), key=lambda t: -t[1])[:3]
    return {'total': int(m[1].replace(',', '')), 'weeks': [week[k] for k in sorted(week)][-WEEKS:], 'repos': len(repos),
            'stars': sum(r['stargazers_count'] for r in repos), 'code': [[k, v / sum(code.values())] for k, v in top]}


def font(size):
    return ImageFont.truetype(str(HERE / 'BebasNeue-Regular.ttf'), size)


def fit(text, size, width):
    while font(size).getlength(text) > width:
        size -= 2
    return font(size)


def sheet(w, h):
    im = Image.new('RGB', (round(w * K), round(h * K)), 'white')
    return im, ImageDraw.Draw(im), im.width, im.height


def weeks(s, w, h):
    im, d, W, H = sheet(w, h)
    n = f"{s['total']:,}"
    d.text((60, 150), n, font=font(300), fill=INK, anchor='lm')
    x = 60 + font(300).getlength(n) + 40
    d.text((x, 96), 'CONTRIBUTION' + 'S' * (s['total'] != 1), font=font(112), fill=INK, anchor='lm')
    d.text((x, 198), 'IN THE LAST YEAR, SHOWN BY WEEK', font=font(70), fill=SOFT, anchor='lm')
    v = [n for _, n in s['weeks']]
    step = next(k for k in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 5000) if max(v + [1]) / k <= 4)
    top = step * -(-max(v + [1]) // step)
    x0, x1, y0, y1 = 150, W - 60, 330, H - 118
    for t in range(0, top + 1, step):
        y = y1 - (y1 - y0) * t / top
        d.line((x0, y, x1, y), fill=SOFT if t == 0 else HAIR, width=4 if t == 0 else 3)
        d.text((x0 - 24, y + 3), f'{t:,}', font=font(58), fill=SOFT, anchor='rm')
    slot, peak, last = (x1 - x0) / len(v), v.index(max(v)), None
    for i, (day, n) in enumerate(s['weeks']):
        cx = x0 + slot * (i + .5)
        if n:
            y = min(y1 - (y1 - y0) * n / top, y1 - 12)     # one contribution must still be visible
            d.rounded_rectangle((cx - slot * .33, y, cx + slot * .33, y1 - 2), 6, fill=BRICK, corners=(True, True, False, False))
            if i == peak:
                d.text((cx, y - 34), str(n), font=font(72), fill=INK, anchor='mm')
        m = date.fromisoformat(day).strftime('%b').upper()
        if m != last and (last is not None or date.fromisoformat(day).day <= 7) and i < len(v) - 1:
            d.text((cx - slot * .33, y1 + 48), m, font=font(62), fill=SOFT, anchor='lm')
        last = m
    return im


def code(s, w, h):
    im, d, W, H = sheet(w, h)
    d.text((56, 84), 'LANGUAGES', font=font(104), fill=INK, anchor='lm')
    for i, (name, p) in enumerate(s['code']):
        y = 196 + i * 166
        t = f'{p:.0%}' if p >= .01 else '<1%'
        d.text((56, y), name.upper(), font=fit(name.upper(), 88, W - 270), fill=INK, anchor='lm')
        d.text((W - 56, y), t, font=font(88), fill=INK, anchor='rm')
        d.rounded_rectangle((56, y + 52, W - 56, y + 82), 10, fill=TRACK)
        d.rounded_rectangle((56, y + 52, 56 + max(20, (W - 112) * p), y + 82), 10, fill=BRICK)
    d.line((56, H - 146, W - 56, H - 146), fill=HAIR, width=4)
    for x, a, n, k in ((56, 'lm', s['repos'], 'REPO'), (W - 56, 'rm', s['stars'], 'STAR')):
        t = f"{n:,} {k}{'S' * (n != 1)}"
        d.text((x, H - 78), t, font=fit(t, 84, W / 2 - 80), fill=INK, anchor=a)
    return im


def lay(base, im, quad):
    """Multiply a flat print onto its sheet of paper in the picture (corners: tl, tr, br, bl)."""
    q = 2
    w, h = im.size
    src, dst = [(0, 0), (w, 0), (w, h), (0, h)], [(x * q, y * q) for x, y in quad]
    a, b = [], []
    for (u, v), (x, y) in zip(src, dst):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    k = np.linalg.solve(np.array(a, float), np.array(b, float))
    im = im.resize((w, h))
    f = im.transform((base.width * q, base.height * q), Image.PERSPECTIVE, tuple(k), Image.BICUBIC, fillcolor='white')
    return ImageChops.multiply(base, f.resize(base.size, Image.LANCZOS))


def main():
    s = fetch()
    meta = json.loads((HERE / 'base.json').read_text())
    im = Image.open(HERE / 'base.webp').convert('RGB')
    for draw, key in ((weeks, 'weeks'), (code, 'code')):
        im = lay(im, draw(s, *meta[key]['size']), meta[key]['quad'])
    for i, (a, b) in enumerate(zip(CUTS, CUTS[1:]), 2):
        im.crop((a, 0, b, im.height)).save(OUT / f'stats-{i}.webp', quality=90, method=6)
    print(json.dumps({k: v for k, v in s.items() if k != 'weeks'}), 'weekly sum', sum(n for _, n in s['weeks']))


if __name__ == '__main__':
    main()
