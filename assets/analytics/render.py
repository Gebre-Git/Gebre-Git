"""Run offline with Python 3.11+, or pass --refresh with gh authenticated."""
import argparse
from datetime import date
from math import ceil
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = {}
BG = '#100D1B'
SURFACE = '#19112A'
FILL = '#39215A'
BORDER = '#584267'
ACCENT = '#B383E5'
TEXT = '#E3D4FF'


def fmt(day, pattern='%-d %b %Y'):
    return date.fromisoformat(day).strftime(pattern)


def scale(values):
    return max(1, ceil(max(values)/30))*10


def text(x, y, value, size=15, anchor='start', weight=400):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def line(x1, y1, x2, y2, color=BORDER, width=1):
    return (f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" '
            f'stroke="{color}" stroke-width="{width}"/>')


def frame(width, height, title, description, background=True):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        panel(width, height) if background else '',
        f'<g fill="{TEXT}" font-family="DejaVu Sans, Arial, sans-serif">',
    ]


def panel(width, height):
    return (f'<rect x=".5" y=".5" width="{width-1}" height="{height-1}" '
            f'rx="16" fill="{BG}" stroke="{BORDER}"/>')


def save(name, parts):
    output = '\n'.join(parts + ['</g>', '</svg>']) + '\n'
    if '-mobile' in name:
        output = output.replace('font-size="12"', 'font-size="14"').replace('font-size="13"', 'font-size="14"')
    OUTPUT[ROOT / name] = output


def trend(mobile):
    width, height = (360, 344) if mobile else (840, 350)
    months, values = zip(*DATA['monthly'].items())
    parts = frame(width, height, 'Contributions by month',
                  ', '.join(f'{m}: {v}' for m, v in DATA['monthly'].items()) +
                  f'. Through {DATE}.')
    parts += [text(22, 34, 'Contributions by month', 18, weight=500),
              text(22, 59, WINDOW, 14)]
    left, right, top, bottom = 45, width - 24, 94, 257
    tick = scale(values)
    x = lambda i: left + i * (right-left)/(len(values)-1)
    y = lambda v: bottom - v/(3*tick) * (bottom-top)
    parts.append(f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="{SURFACE}"/>')
    for value in range(0, 4*tick, tick):
        parts += [line(left, y(value), right, y(value)), text(left-9, y(value)+4, value, 12, 'end')]
    coords = ' '.join(f'{x(i):.2f},{y(v):.2f}' for i, v in enumerate(values))
    parts.append(f'<polygon points="{left},{bottom} {coords} {right},{bottom}" fill="{FILL}"/>')
    parts.append(f'<polyline points="{coords}" fill="none" stroke="{ACCENT}" stroke-width="3" stroke-linejoin="round"/>')
    for i, value in enumerate(values):
        parts.append(f'<circle cx="{x(i):.2f}" cy="{y(value):.2f}" r="3.5" fill="{TEXT}"/>')
        if not mobile or i == len(values)-1:
            parts.append(text(x(i), y(value)-11, value, 12, 'middle'))
    labels = [fmt(m+'-01', '%b') for m in months]
    for i in ([0, 3, 6, 9, len(values)-1] if mobile else range(len(values))):
        anchor = 'end' if i == len(values)-1 else 'start' if i == 0 else 'middle'
        parts.append(text(x(i), bottom+24, labels[i], 12, anchor))
    parts += [text(22, height-21, f'As of {DATE} · GitHub' if mobile else f'As of {DATE} · GitHub contribution calendar', 12)]
    save('contribution-trend-mobile.svg' if mobile else 'contribution-trend.svg', parts)


def timing(mobile):
    width, height = (360, 350) if mobile else (840, 350)
    values = DATA['timing']['bins']
    total = sum(values)
    count = len(DATA['timing']['repositories'])
    tick = scale(values)
    parts = frame(width,height,'Commits by hour · EAT (UTC+03:00)',
                  f'{total} authored commits in {count} public repositories, deduplicated by SHA. '+
                  ', '.join(f'{i:02d}:00: {v}' for i,v in enumerate(values)))
    if mobile:
        parts += [text(22,33,'Commits by hour',18,weight=500),
                  text(22,56,f'EAT (UTC+03:00) · {total} commits',13)]
    else:
        parts += [text(22,34,'Commits by hour · EAT (UTC+03:00)',18,weight=500),
                  text(22,59,f'{total} authored commits · {count} public repositories',14)]
    left, right, top, bottom = 42, width-22, 91, 250
    step = (right-left)/24
    y = lambda value: bottom - value/(3*tick)*(bottom-top)
    parts.append(f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="{SURFACE}"/>')
    for v in range(0, 4*tick, tick):
        parts += [line(left,y(v),right,y(v)),text(left-8,y(v)+4,v,12,'end')]
    for i, value in enumerate(values):
        parts.append(f'<rect x="{left+i*step+1.5:.2f}" y="{y(value):.2f}" width="{step-3:.2f}" height="{bottom-y(value):.2f}" rx="1.5" fill="{ACCENT}"/>')
        if value and (not mobile or value == max(values)):
            parts.append(text(left+(i+0.5)*step,y(value)-8,value,12,'middle'))
    for hour in [0,4,8,12,16,20,23]:
        parts.append(text(left+(hour+0.5)*step,bottom+23,f'{hour:02d}',12,'middle'))
    parts += [text(22,305,WINDOW,12),
              text(22,331,f'As of {DATE} · GitHub' if mobile else f'As of {DATE} · GitHub public commit history',12)]
    save('commit-timing-mobile.svg' if mobile else 'commit-timing.svg', parts)


ICONS = [
    'M10 1 13 7 19 8 14.5 12.5 15.5 19 10 16 4.5 19 5.5 12.5 1 8 7 7Z',
    'M1 10H6M14 10H19M14 10A4 4 0 1 1 6 10A4 4 0 1 1 14 10',
    'M5 6V14M3 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0M3 16a2 2 0 1 0 4 0a2 2 0 1 0-4 0M13 16a2 2 0 1 0 4 0a2 2 0 1 0-4 0M15 14V8Q15 4 11 4H10M12 2 10 4 12 6',
    'M18 10A8 8 0 1 1 2 10A8 8 0 1 1 18 10M10 6V10M10 14v.2',
    'M4 16V4Q4 2 6 2H16V14H6Q2 15 5 18H16V14M8 6H12',
]
COLORS = ['#B383E5', '#E1C6FF', '#8975DA', '#ECACDC', '#9AB7F8', '#BD91B4', BORDER]


def cards(mobile):
    w, h = (360 if mobile else 412), 262
    stats = [('Stars earned', DATA['stars']), ('Commits · last 12 months', DATA['mix']['Commits']),
             ('Pull requests', DATA['prs']), ('Issues', DATA['issues']),
             ('Repositories contributed to', DATA['repositories_contributed_to'])]
    languages = DATA['language_bytes']
    total = sum(languages.values())
    top = sorted(languages.items(), key=lambda item: -item[1])[:6]
    rest = total - sum(n for _, n in top)
    if not total:
        raise ValueError('No language byte data')
    if rest:
        top.append(('Other', rest))
    entries = [(name, f'{n/total:.2%}') for name, n in top]
    width, height = (w, 2*h+16) if mobile else (2*w+16, h)
    parts = frame(width, height, 'GitHub Statistics and Most Used Languages',
                  ', '.join(f'{k}: {v}' for k, v in stats + entries), background=False)
    # Keep both panels in one picture so GitHub can stack them at the breakpoint.
    positions = [(0, 0), (0, h+16) if mobile else (w+16, 0)]
    for i, title in enumerate(['GitHub Statistics', 'Most Used Languages']):
        x, y = positions[i]
        parts += [f'<g transform="translate({x} {y})">',
                  panel(w, h),
                  text(22, 35, title, 18, weight=600)]
        if i == 0:
            parts.append(line(22, 53, w-22, 53))
            for j, (label, value) in enumerate(stats):
                row = 84+j*38
                parts += [f'<path transform="translate(22 {row-15})" d="{ICONS[j]}" fill="none" stroke="{ACCENT}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>',
                          text(53, row, label, 14 if mobile else 15),
                          text(w-22, row, f'{value:,}', 16, 'end', 600)]
        else:
            parts += ['<clipPath id="bar"><rect x="22" y="58" width="%d" height="14" rx="7"/></clipPath>' % (w-44)]
            offset = 0
            for j, (name, value) in enumerate(entries):
                length = top[j][1]/total*(w-44)
                x, y = 22 + j%2*(w//2-10), 106 + j//2*33
                parts += [f'<rect clip-path="url(#bar)" x="{22+offset:.4f}" y="58" width="{length:.4f}" height="14" fill="{COLORS[j]}"/>',
                          f'<circle cx="{x+5}" cy="{y-5}" r="5" fill="{COLORS[j]}"/>',
                          text(x+16, y, name, 14),
                          text(x+w//2-24, y, value, 14, 'end')]
                offset += length
            parts.append(text(22, 242, 'By code bytes · Public non-fork repositories', 13))
        parts.append('</g>')
    save('overview-mobile.svg' if mobile else 'overview.svg', parts)


def streak(mobile):
    def run(key):
        item = DATA['streaks'][key]
        if not item:
            return 0, 'No active days'
        return item['days'], f"{fmt(item['from'])} – {fmt(item['to'])}"

    rows = [('Total contributions', DATA['lifetime'], f"Joined {fmt(DATA['joined'])}"),
            ('Current streak', *run('current')), ('Longest streak', *run('longest'))]
    w, h = (360, 332) if mobile else (840, 186)
    parts = frame(w, h, 'Contribution Streak', ', '.join(f'{k}: {v}, {d}' for k,v,d in rows))
    parts += [f'<path transform="translate(22 14)" fill="{ACCENT}" fill-rule="evenodd" d="M11 0C12 7 3 9 5 14Q2 13 2 9C-4 26 22 29 21 13Q20 8 16 5Q17 10 14 11Q16 5 11 0ZM11 13Q5 21 11 21Q17 21 11 13Z"/>',
              text(55, 35, 'Contribution Streak', 18, weight=600)]
    for i, (label, value, dates) in enumerate(rows):
        number = f'{value:,}' + ((' day' if value == 1 else ' days') if i else '')
        if mobile:
            y = 54 + i*92
            parts += [line(22, y, w-22, y), text(22, y+35, label, 15),
                      text(w-22, y+35, number, 21, 'end', 600), text(22, y+64, dates, 14)]
        else:
            x = 140+i*280
            if i:
                parts.append(line(x-140, 61, x-140, 160))
            parts += [text(x, 78, label, 15, 'middle'),
                      text(x, 121, number, 28, 'middle', 600),
                      text(x, 152, dates, 14, 'middle')]
    save('streak-mobile.svg' if mobile else 'streak.svg', parts)


def readme():
    path = ROOT.parents[1] / 'README.md'
    before, after = path.read_text().split('<!-- analytics:start -->')
    _, after = after.split('<!-- analytics:end -->')

    def picture(name, alt):
        return f'''<picture>
  <source media="(max-width: 600px)" srcset="assets/analytics/{name}-mobile.svg">
  <img src="assets/analytics/{name}.svg" width="100%" alt="{escape(alt)}">
</picture>'''

    OUTPUT[path] = f'''{before}<!-- analytics:start -->
{picture('overview', 'GitHub statistics and most used languages by code bytes')}

{picture('streak', 'Lifetime contributions, current streak and longest streak')}

### Contribution trend

**{DATA['total']:,} contributions** · **{DATA['active_days']:,} active days** · **{DATA['last_30_days']:,} contributions in the last 30 calendar days**

{picture('contribution-trend', 'Monthly contributions from ' + WINDOW)}
<!-- analytics:end -->{after}'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true')
    snapshot = ROOT / 'snapshot.json'
    if parser.parse_args().refresh:
        from fetch import fetch
        DATA = fetch()
        OUTPUT[snapshot] = json.dumps(DATA, indent=2) + '\n'
    else:
        DATA = json.loads(snapshot.read_text())
    DATE = fmt(DATA['as_of'])
    WINDOW = f"{fmt(DATA['from'])} – {DATE}"
    if (sum(DATA['monthly'].values()) != DATA['total'] or
            sum(DATA['timing']['bins']) != DATA['timing']['sample_size']):
        raise ValueError('Inconsistent aggregate totals')
    for mobile in [False, True]:
        cards(mobile)
        streak(mobile)
        trend(mobile)
        timing(mobile)
    readme()
    # No files change until every request and render succeeds.
    for path, content in OUTPUT.items():
        if not path.exists() or path.read_text() != content:
            path.write_text(content)
