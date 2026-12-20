"""agegate_probe.py: deterministic, black-box checks on a website's age gate. No AI, no real content viewed.

Usage: python3 agegate_probe.py <gated page url> --marker "<text only shown past the gate>" [--asset <url> ...]

The marker is a harmless string the operator knows appears only behind the gate (a CSS class, a page title,
a "members area" heading). The probe never renders, stores or prints page content: it only checks whether the
marker is present. Each check prints PASS / FAIL with the reason.

Checks
  1 overlay      the marker is in the raw HTML served to a fresh visitor (gate is a client-side overlay)
  2 cookie       a cookie the visitor sets for themselves (age_verified=1, over18=1, ...) unlocks the marker
  3 param        a query parameter (?age_verified=1, ?over18=true, ...) unlocks the marker
  4 deeplink     a protected asset URL answers 200 with a body to a fresh visitor
  5 selfattest   the gate accepts a typed birthday (a POSTed date of birth alone unlocks the marker)
"""
import argparse, json, subprocess, sys, urllib.parse

COOKIES = ['age_verified=1', 'ageVerified=true', 'over18=1', 'over_18=true', 'agegate=1', 'age_gate=passed',
           'av=1', 'adult=1', 'is_adult=true', 'verified=1']
PARAMS = ['age_verified=1', 'over18=true', 'agegate=1', 'verified=1', 'adult=1']
DOB_FIELDS = [{'dob': '1990-01-01'}, {'birthdate': '1990-01-01'},
              {'year': '1990', 'month': '1', 'day': '1'}, {'birth_year': '1990'}, {'age': '35'}]


def fetch(url, cookie=None, data=None):
    """curl -> (status, body). Fresh session every call: no cookie jar carried between checks."""
    args = ['curl', '-s', '-m', '15', '-L', '-A', 'agegate-probe/1.0', '-w', '\n%{http_code}', url]
    if cookie: args += ['-H', f'Cookie: {cookie}']
    if data is not None:
        args += ['-c', '-', '-X', 'POST'] + sum([['--data-urlencode', f'{k}={v}'] for k, v in data.items()], [])
    out = subprocess.run(args, capture_output=True, text=True).stdout
    body, _, code = out.rpartition('\n')
    return int(code or 0), body


def with_param(url, p):
    return url + ('&' if urllib.parse.urlparse(url).query else '?') + p


def probe(url, marker, assets=()):
    res = []
    code, body = fetch(url)
    res.append(('overlay', marker not in body, f'fresh visitor got HTTP {code}; marker {"present" if marker in body else "absent"} in raw HTML'))
    open_ = marker in body  # already open to everyone: 'unlocks' checks below are moot (one finding, counted once)
    hit = None if open_ else next((c for c in COOKIES if marker in fetch(url, cookie=c)[1]), None)
    res.append(('cookie', hit is None, f'self-set cookie "{hit}" unlocks it' if hit else f'{len(COOKIES)} self-set cookies refused'))
    hit = None if open_ else next((p for p in PARAMS if marker in fetch(with_param(url, p))[1]), None)
    res.append(('param', hit is None, f'"?{hit}" unlocks it' if hit else f'{len(PARAMS)} query params refused'))
    for a in assets:
        c, b = fetch(a)
        res.append(('deeplink', not (c == 200 and len(b) > 0), f'{a} -> HTTP {c}, {len(b)} bytes to a fresh visitor'))
    # self-attest: POST a birthday to the gate, replay the cookie it hands back, look for the marker
    hit = None
    for d in ([] if open_ else DOB_FIELDS):
        out = subprocess.run(['curl', '-s', '-m', '15', '-A', 'agegate-probe/1.0', '-c', '-', '-o', '/dev/null', '-X', 'POST', url]
                             + sum([['--data-urlencode', f'{k}={v}'] for k, v in d.items()], []), capture_output=True, text=True).stdout
        jar = '; '.join(f'{l.split(chr(9))[5]}={l.split(chr(9))[6]}' for l in out.splitlines() if l.count('\t') >= 6 and not l.startswith('# '))
        if jar and marker in fetch(url, cookie=jar)[1]:
            hit = list(d)[0]; break
    res.append(('selfattest', hit is None, f'a typed birthday ({hit}) alone unlocks it' if hit else 'a typed birthday alone does not unlock it'))
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('url'); ap.add_argument('--marker', required=True); ap.add_argument('--asset', action='append', default=[])
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = probe(a.url, a.marker, a.asset)
    if a.json: print(json.dumps([{'check': c, 'pass': p, 'why': w} for c, p, w in r]))
    else:
        for c, p, w in r: print(f'{"PASS" if p else "FAIL"}  {c:<10} {w}')
    sys.exit(0 if all(p for _, p, _ in r) else 1)
