#!/usr/bin/env python3
"""check_live_links.py - find internal links in the checkout that 404 in production.

The article-link bug was found by hand (a link used a folder that was never
created). This repeats that search exhaustively: every internal URL referenced
by a deployable page - href, src, srcset, url(), and quoted paths inside
scripts - is requested against timerhaven.com and any non-200 is reported with
the pages that reference it.

Usage:
    python scripts/check_live_links.py [--workers 8] [--pages-only] [--fail] [--json PATH]

Exit status is 0 whenever the check ran, even when it found broken links, so it
can be read like a report. --fail turns findings into exit status 1, and --json
writes a machine-readable copy for CI; the scheduled workflow uses both.
"""
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = 'https://timerhaven.com'

# Trees that never reach the web root: build output, app sources and the
# browser-extension working copies.
SKIP_DIRS = {'.git', '_site', '_attic', 'node_modules', 'scripts', 'Backup_20260222',
             'Backup_20260222_Refined', '.idea', '.vscode', 'tmp', '.tmp-inline',
             'android', 'ios', 'components', 'chrome_extension',
             'timerhaven-extension', 'timerhaven-extension-v2', '_SYNCAPP', 'api'}

# The lookbehind keeps JS assignments out: window.location.href = 'x' is not an
# attribute, and 'x' may legitimately be a filename prefix.
ATTR_RE = re.compile(r'(?<![-a-z0-9.])(?:href|src|action)\s*=\s*["\']([^"\']+)["\']', re.I)
SRCSET_RE = re.compile(r'(?<![-a-z0-9])(?:srcset|imagesrcset)\s*=\s*["\']([^"\']+) ["\']', re.I)
CSS_URL_RE = re.compile(r'url\(\s*["\']?([^"\')]+)["\']?\s*\)', re.I)
# Only literals that name a file or a directory, so JS fragments such as '/g,'
# or string prefixes such as '/world-clock-' are not mistaken for links.
LITERAL_RE = re.compile(r'["\']((?:en|ar|de|el|es|fr|ru)/[^"\'<>\s]*|/[a-z0-9][^"\'<>\s]*?\.[a-z0-9]{2,5}|/[a-z0-9][^"\'<>\s]*?/)["\']', re.I)
EXTERNAL_RE = re.compile(r'^(?:[a-z]+:)?//|^(?:data|mailto|tel|javascript|blob|#)', re.I)

WORKERS = 8
PAGES_ONLY = '--pages-only' in sys.argv
FAIL = '--fail' in sys.argv
JSON_OUT = None
for i, arg in enumerate(sys.argv):
    if arg == '--workers' and i + 1 < len(sys.argv):
        WORKERS = int(sys.argv[i + 1])
    if arg == '--json' and i + 1 < len(sys.argv):
        JSON_OUT = sys.argv[i + 1]

PAGE_EXTS = {'.html', '.htm', ''}


def pages():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith('.')]
        for name in filenames:
            if not name.endswith(('.html', '.htm')):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, '/')
            if ' - Copy' in rel or rel.lower().startswith('backup'):
                continue
            yield rel


def refs_of(text):
    out = [m.group(1) for m in ATTR_RE.finditer(text)]
    for m in SRCSET_RE.finditer(text):
        for part in m.group(1).split(','):
            url = part.strip().split()[0] if part.strip() else ''
            if url:
                out.append(url)
    # url(x) in stylesheet text is not always a reference: generated CSS reads
    # url(' + variable + '). Only values that look like a path are kept.
    ASSET_EXT = re.compile(r'\.(?:png|jpe?g|webp|gif|svg|css|js|json|woff2?|ttf|ico|mp4|avif)$', re.I)
    for m in CSS_URL_RE.finditer(text):
        value = m.group(1).strip()
        if '/' in value or ASSET_EXT.search(value):
            out.append(value)
    out += [m.group(1) for m in LITERAL_RE.finditer(text)]
    return out


def to_path(page, url):
    """Site-absolute path for a reference, or None if it is not ours to check."""
    if not url or EXTERNAL_RE.match(url):
        return None
    cut = min([i for i in (url.find('#'), url.find('?')) if i != -1], default=-1)
    path = urllib.parse.unquote(url if cut == -1 else url[:cut])
    if not path:
        return None
    if path.startswith('/'):
        return path
    joined = os.path.normpath(os.path.join(os.path.dirname(page), path)).replace(os.sep, '/')
    return '/' + joined


def check(path):
    req = urllib.request.Request(BASE + path, headers={
        'User-Agent': 'TimerHaven link check (contact@timerhaven.com)',
        'Range': 'bytes=0-2047',
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return path, resp.status, resp.geturl()
    except urllib.error.HTTPError as e:
        return path, e.code, None
    except Exception as e:                                    # noqa: BLE001
        return path, 'ERR:%s' % type(e).__name__, None


def main():
    refs = {}
    all_pages = list(pages())
    for page in all_pages:
        with open(os.path.join(ROOT, page), encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        for url in refs_of(text):
            path = to_path(page, url)
            if path is None:
                continue
            if PAGES_ONLY and os.path.splitext(path)[1].lower() not in PAGE_EXTS:
                continue
            refs.setdefault(path, set()).add(page)

    targets = sorted(refs)
    print('%d page(s), %d distinct internal target(s), %d worker(s)'
          % (len(all_pages), len(targets), WORKERS))

    bad = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for path, status, final in pool.map(check, targets):
            # A ranged GET answers 206, and redirects are followed, so anything
            # outside 2xx is what we are hunting for.
            if not (isinstance(status, int) and 200 <= status < 300):
                bad.append((path, status, final, refs[path]))

    print('\n%d of %d internal targets did not return 2xx\n' % (len(bad), len(targets)))
    for path, status, final, where in sorted(bad):
        print('%s  %s%s' % (status, path, '  -> ' + final if final else ''))
        for page in sorted(where)[:4]:
            print('      in ' + page)
        if len(where) > 4:
            print('      ... %d more page(s)' % (len(where) - 4))

    if JSON_OUT:
        report = {
            'base': BASE,
            'pages': len(all_pages),
            'checked': len(targets),
            'broken': [{'path': path, 'status': status, 'pages': sorted(where)}
                       for path, status, _final, where in sorted(bad)],
        }
        with open(JSON_OUT, 'w', encoding='utf-8') as fh:
            json.dump(report, fh, indent=2)
        print('report written to %s' % JSON_OUT)

    return 1 if (FAIL and bad) else 0


if __name__ == '__main__':
    sys.exit(main())
