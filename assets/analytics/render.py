"""Render the public aggregate snapshot as self-contained desktop and mobile SVGs.

Run with Python 3 from any directory. No network or third-party packages required.
Calendar totals include all visible contribution activity. The mix covers four
GraphQL contribution types. Timing uses authored dates from public default-branch
histories, filtered by GitHub author identity and deduplicated by commit SHA.
"""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / 'snapshot.json').read_text())
BG = '#100D1B'
SURFACE = '#19112A'
FILL = '#39215A'
BORDER = '#584267'
ACCENT = '#B383E5'
TEXT = '#E3D4FF'
DATE = '10 Dec 2026'


def text(x, y, value, size=15, anchor='start', weight=400):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def line(x1, y1, x2, y2, color=BORDER, width=1):
    return (f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" '
            f'stroke="{color}" stroke-width="{width}"/>')


def frame(width, height, title, description):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="16" '
        f'fill="none" stroke="{BORDER}"/>',
        f'<g fill="{TEXT}" font-family="DejaVu Sans, Arial, sans-serif">',
    ]


def save(name, parts):
    output = '\n'.join(parts + ['</g>', '</svg>']) + '\n'
    if '-mobile' in name:
        output = output.replace('font-size="12"', 'font-size="14"').replace('font-size="13"', 'font-size="14"')
    (ROOT / name).write_text(output)


def trend(mobile):
    width, height = (360, 344) if mobile else (840, 350)
    months, values = zip(*DATA['monthly'].items())
    parts = frame(width, height, 'Contributions by month',
                  ', '.join(f'{m}: {v}' for m, v in DATA['monthly'].items()) +
                  '. December 2026 is partial. Snapshot through 10 December 2026.')
    parts += [text(22, 34, 'Contributions by month', 18, weight=500),
              text(22, 59, 'December 2026 partial' if mobile else 'Dec 2025 – Dec 2026 · December 2026 partial', 14)]
    left, right, top, bottom = 45, width - 24, 94, 257
    x = lambda i: left + i * (right-left)/(len(values)-1)
    y = lambda v: bottom - v/180 * (bottom-top)
    parts.append(f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="{SURFACE}"/>')
    for value in [0, 60, 120, 180]:
        parts += [line(left, y(value), right, y(value)), text(left-9, y(value)+4, value, 12, 'end')]
    coords = ' '.join(f'{x(i):.2f},{y(v):.2f}' for i, v in enumerate(values))
    parts.append(f'<polygon points="{left},{bottom} {coords} {right},{bottom}" fill="{FILL}"/>')
    parts.append(f'<polyline points="{coords}" fill="none" stroke="{ACCENT}" stroke-width="3" stroke-linejoin="round"/>')
    for i, value in enumerate(values):
        parts.append(f'<circle cx="{x(i):.2f}" cy="{y(value):.2f}" r="3.5" fill="{TEXT}"/>')
        if not mobile or i == 12:
            parts.append(text(x(i), y(value)-11, value, 12, 'middle'))
    labels = ['Dec ’25','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec ’26']
    for i in ([0,3,6,9,12] if mobile else range(13)):
        anchor = 'end' if i == 12 else 'start' if i == 0 else 'middle'
        parts.append(text(x(i), bottom+24, labels[i], 12, anchor))
    parts += [text(22, height-21, f'As of {DATE} · GitHub' if mobile else f'As of {DATE} · GitHub contribution calendar', 12)]
    save('contribution-trend-mobile.svg' if mobile else 'contribution-trend.svg', parts)


def mix(mobile):
    width, height = (360, 412) if mobile else (840, 420)
    counts = DATA['mix']
    total = sum(counts.values())
    parts = frame(width, height, 'Contribution mix by activity type',
                  f'{total} contributions across four public API categories. '
                  'Each axis runs from zero at the center to 100 percent at its endpoint. ' +
                  ', '.join(f'{k}: {v} ({v/total:.1%})' for k,v in counts.items()))
    cx, cy = width / 2, 190
    radius = 86 if mobile else 100
    parts += [line(cx-radius, cy, cx+radius, cy, ACCENT, 1.5),
              line(cx, cy-radius, cx, cy+radius, ACCENT, 1.5)]
    categories = [
        ('Commits', 'Commits', -1, 0, cx-radius-14, cy-18, 'end'),
        ('PR reviews', 'Code review', 0, -1, cx, cy-radius-62, 'middle'),
        ('Issues', 'Issues', 1, 0, cx+radius+14, cy-18, 'start'),
        ('Pull requests', 'Pull requests', 0, 1, cx, cy+radius+26, 'middle'),
    ]
    points = []
    for key, label, dx, dy, label_x, label_y, anchor in categories:
        fraction = counts[key] / total
        points.append((cx + dx*radius*fraction, cy + dy*radius*fraction))
        parts += [text(label_x, label_y, f'{fraction:.1%}', 16, anchor, 500),
                  text(label_x, label_y+20, label, 14, anchor),
                  text(label_x, label_y+40, counts[key], 14, anchor)]
    coordinates = ' '.join(f'{x:.3f},{y:.3f}' for x, y in points)
    parts.append(f'<polygon points="{coordinates}" fill="{FILL}" '
                 f'stroke="{ACCENT}" stroke-width="2.5" stroke-linejoin="round"/>')
    for x, y in sorted(set(points)):
        parts.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="3.5" '
                     f'fill="{TEXT}" stroke="{ACCENT}" stroke-width="1.5"/>')
    if mobile:
        parts += [text(cx, 371, '11 Dec 2025 – 10 Dec 2026', 14, 'middle'),
                  text(cx, 391, f'As of {DATE} · GitHub GraphQL', 12, 'middle')]
    else:
        parts.append(text(cx, 400,
                          f'11 Dec 2025 – 10 Dec 2026 · As of {DATE} · GitHub GraphQL',
                          14, 'middle'))
    save('contribution-mix-mobile.svg' if mobile else 'contribution-mix.svg', parts)


def timing(mobile):
    width, height = (360, 350) if mobile else (840, 350)
    values = DATA['timing']['bins']
    total = sum(values)
    parts = frame(width,height,'Commits by hour · EAT (UTC+03:00)',
                  f'{total} authored commits in four public repositories, deduplicated by SHA. '+
                  ', '.join(f'{i:02d}:00: {v}' for i,v in enumerate(values)))
    if mobile:
        parts += [text(22,33,'Commits by hour',18,weight=500),
                  text(22,56,'EAT (UTC+03:00) · 149 authored commits',13)]
    else:
        parts += [text(22,34,'Commits by hour · EAT (UTC+03:00)',18,weight=500),
                  text(22,59,'149 authored commits · Four public repositories',14)]
    left, right, top, bottom = 42, width-22, 91, 250
    step = (right-left)/24
    y = lambda value: bottom - value/30*(bottom-top)
    parts.append(f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="{SURFACE}"/>')
    for v in [0,10,20,30]:
        parts += [line(left,y(v),right,y(v)),text(left-8,y(v)+4,v,12,'end')]
    for i, value in enumerate(values):
        parts.append(f'<rect x="{left+i*step+1.5:.2f}" y="{y(value):.2f}" width="{step-3:.2f}" height="{bottom-y(value):.2f}" rx="1.5" fill="{ACCENT}"/>')
        if value and (not mobile or value == max(values)):
            parts.append(text(left+(i+0.5)*step,y(value)-8,value,12,'middle'))
    for hour in [0,4,8,12,16,20,23]:
        parts.append(text(left+(hour+0.5)*step,bottom+23,f'{hour:02d}',12,'middle'))
    parts += [text(22,305,'11 Dec 2025 – 10 Dec 2026 · Authored hour',12),
              text(22,331,f'As of {DATE} · GitHub' if mobile else f'As of {DATE} · GitHub public commit history',12)]
    save('commit-timing-mobile.svg' if mobile else 'commit-timing.svg', parts)


if __name__ == '__main__':
    assert sum(DATA['monthly'].values()) == DATA['total']
    assert sum(DATA['timing']['bins']) == DATA['timing']['sample_size']
    for mobile in [False, True]:
        trend(mobile)
        mix(mobile)
        timing(mobile)
