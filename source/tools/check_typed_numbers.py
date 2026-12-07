#!/usr/bin/env python3
"""Lists the numbers typed by hand in the text of the report, outside {{ }}: the figures that will not follow a change of the model.

    python3 tools/check_typed_numbers.py                 # count per section, English text
    python3 tools/check_typed_numbers.py --show cost     # every typed number of one section, with the words around it
    python3 tools/check_typed_numbers.py --lang fr

Not every typed number is a fault: a year, a date, a chapter number, a line name (RER B, line 14) or a figure quoted from a source
with its [[key]] may stay as written. What should not stay typed is a figure of the plan or of its results: give it a variable in
the library of numbers (src/sections/library/library.json) and write {{ v.<name> | format }}.
"""
import argparse, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEC = os.path.join(ROOT, 'src', 'sections')
SKIP = {'sources', 'library'}
NUM = re.compile(r'(?<![\w.,#])(\d+(?:[.,  ]\d+)*)(?![\w])')
YEAR = re.compile(r'^(1[89]|20|21)\d\d$')


def plain(text):
    text = re.sub(r'<!--.*?-->', ' ', text, flags=re.S)
    text = re.sub(r'<(svg|style|script)\b.*?</\1>', ' ', text, flags=re.S)
    text = re.sub(r'\{\{.+?\}\}', ' • ', text)                 # a figure from the model
    text = re.sub(r'\[\[[^\]]*\]\]', '†', text)               # a citation: the figure before it is sourced
    text = re.sub(r'<[^>]+>', ' ', text)
    return re.sub(r'\s+', ' ', text)


def typed(text):
    """[(number, context, cited)] of the numbers of a text that are not years, not names of lines and not inside {{ }}."""
    t = plain(text); out = []
    for m in NUM.finditer(t):
        n = m.group(1); before = t[max(0, m.start() - 60):m.start()]; after = t[m.end():m.end() + 60]
        if YEAR.match(n) and not re.match(r'\s*(%|km|min|m\b|trains|€|bn|billion|million)', after): continue
        if re.search(r'(RER|line|ligne|lines|lignes|metro|métro|Chapter|chapitre|chapter|Annex|annexe|part|partie|V\.|fiche|n°|no\.|Drucksache|step)\s*$', before, re.I): continue
        if re.match(r'\s*(st|nd|rd|th|e|er)\b', after): continue
        cited = '†' in t[m.end():m.end() + 120].split('.')[0]
        out.append((n, (before[-50:] + '[' + n + ']' + after[:50]).strip(), cited))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--show'); ap.add_argument('--lang', default='en'); a = ap.parse_args()
    fn = 'section.html' if a.lang == 'en' else f'section.{a.lang}.html'
    rows = []
    for sid in sorted(os.listdir(SEC)):
        p = os.path.join(SEC, sid, fn)
        if sid in SKIP or not os.path.exists(p): continue
        found = typed(open(p, encoding='utf-8').read())
        if a.show and sid == a.show:
            for n, ctx, cited in found: print(('sourced ' if cited else 'TYPED   ') + ctx)
        rows.append((sid, len(found), sum(1 for x in found if not x[2])))
    if not a.show:
        print(f'{"section":<14}{"typed":>7}{"not cited":>11}')
        for sid, n, nc in sorted(rows, key=lambda r: -r[2]): print(f'{sid:<14}{n:>7}{nc:>11}')
        print(f'{"all":<14}{sum(r[1] for r in rows):>7}{sum(r[2] for r in rows):>11}')


if __name__ == '__main__':
    main()
