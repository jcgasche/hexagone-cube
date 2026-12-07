#!/usr/bin/env python3
"""Keep a copy of the cited reports in the repository, so a reader can download each one from the site.

    python3 source/tools/fetch_reports.py                 # the sources of annex G (benefits) and its pages
    python3 source/tools/fetch_reports.py --all           # every source whose link is a PDF
    python3 source/tools/fetch_reports.py economy cost    # the sources of these sections

Each PDF is saved as reports/<source key>.pdf at the root of the repository and listed in source/src/data/reports.json;
build.py then shows a download link with an icon beside the citation and in the table of sources. Only documents published
by public bodies or released by their authors for free access are copied: a journal article is linked at its publisher
(NO_COPY below). Run it where the network is open (the proxy of the cloud sessions blocks most of these sites).
"""
import glob, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, '..', 'src'); OUT = os.path.join(HERE, '..', '..', 'reports')
DEFAULT = ['review', 'rules', 'revisions', 'intermodal', 'jobs', 'land', 'carbon', 'otherben']
NO_COPY = ('cairn.info', 'ssrn.com', 'sciencedirect.com', 'tandfonline.com', 'jstor.org', 'springer.com', 'wiley.com', 'trid.trb.org', 'elsevier.com')   # publishers: link, do not copy
MAX_MB = 40

def main(argv):
    secs = [os.path.basename(os.path.dirname(f)) for f in glob.glob(os.path.join(SRC, 'sections', '*', 'sources.json'))] if '--all' in argv else ([a for a in argv if not a.startswith('-')] or DEFAULT)
    man_path = os.path.join(SRC, 'data', 'reports.json'); man = json.load(open(man_path)) if os.path.exists(man_path) else {}
    os.makedirs(OUT, exist_ok=True); by_url = {}
    for sec in secs:
        p = os.path.join(SRC, 'sections', sec, 'sources.json'); own = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        text = ''.join(open(f, encoding='utf-8').read() for f in glob.glob(os.path.join(SRC, 'sections', sec, 'section*.html')))
        shared = json.load(open(os.path.join(SRC, 'data', 'sources.json'), encoding='utf-8'))          # shared sources this section cites
        cited = {k.strip() for g in re.findall(r'\[\[([^\]]+)\]\]', text) for k in g.split(',')}
        own.update({k: v for k, v in shared.items() if k in cited and k not in own})
        for k, v in own.items():
            if k in man and os.path.exists(os.path.join(OUT, man[k])): continue
            url = v['url']
            if any(h in url for h in NO_COPY): print('link only ', k); continue
            if url in by_url: man[k] = by_url[url]; continue
            name = k + '.pdf'; dest = os.path.join(OUT, name)
            if not os.path.exists(dest):
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                    data = urllib.request.urlopen(req, timeout=60).read()
                except Exception as e: print('failed    ', k, repr(e)[:80]); continue
                if data[:5] != b'%PDF-': print('not a PDF ', k); continue
                if len(data) > MAX_MB * 1e6: print('too large ', k, round(len(data) / 1e6), 'MB'); continue
                open(dest, 'wb').write(data); print('saved     ', k, round(len(data) / 1e6, 1), 'MB')
            man[k] = name; by_url[url] = name
    json.dump(dict(sorted(man.items())), open(man_path, 'w'), indent=1); print(len(man), 'reports listed in', os.path.relpath(man_path))

if __name__ == '__main__': main(sys.argv[1:])
