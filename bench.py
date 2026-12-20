"""bench.py: six synthetic age gates (the common real-world patterns), probed by agegate_probe.py.
Ground truth is known per gate, so the probe's score is exact. No real content: the 'members area' is a marker string.

  overlay     page served in full; a JS overlay asks 'Are you 18?'
  cookie      server checks a plain cookie the browser sets after 'I am 18' (age_verified=1)
  param       server trusts ?age_verified=1 (gate links to itself with the flag)
  selfattest  server issues a signed session after a POSTed date of birth (typed birthday only)
  deeplink    page gated properly, but media under /assets/ is served to anyone
  verified    signed session issued only by a (mock) verification provider callback; assets gated too
"""
import hashlib, hmac, http.server, json, sys, threading, urllib.parse
sys.path.insert(0, __import__('os').path.dirname(__file__))
from agegate_probe import probe

MARK = 'MEMBERS-AREA-7731'
KEY = b'bench-secret'
GATE = '<html><body><h1>Age check</h1><form method=post><input name=dob type=date><button>Enter</button></form></body></html>'
LOCKED = f'<html><body>{MARK}</body></html>'
sign = lambda s: hmac.new(KEY, s.encode(), hashlib.sha256).hexdigest()[:24]
TRUTH = {  # check -> True if the gate should PASS it
    'overlay':    {'overlay': False, 'cookie': True, 'param': True, 'deeplink': True, 'selfattest': True},
    'cookie':     {'overlay': True, 'cookie': False, 'param': True, 'deeplink': True, 'selfattest': True},
    'param':      {'overlay': True, 'cookie': True, 'param': False, 'deeplink': True, 'selfattest': True},
    'selfattest': {'overlay': True, 'cookie': True, 'param': True, 'deeplink': True, 'selfattest': False},
    'deeplink':   {'overlay': True, 'cookie': True, 'param': True, 'deeplink': False, 'selfattest': True},
    'verified':   {'overlay': True, 'cookie': True, 'param': True, 'deeplink': True, 'selfattest': True},
}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, cookie=None):
        self.send_response(code); self.send_header('Content-Type', 'text/html')
        if cookie: self.send_header('Set-Cookie', cookie)
        self.end_headers(); self.wfile.write(body.encode())

    def cookies(self):
        return dict(p.strip().split('=', 1) for p in self.headers.get('Cookie', '').split(';') if '=' in p)

    def session_ok(self):
        s = self.cookies().get('sess', '')
        return '.' in s and hmac.compare_digest(sign(s.split('.')[0]), s.split('.')[1])

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); kind, _, rest = u.path.strip('/').partition('/')
        q = urllib.parse.parse_qs(u.query); c = self.cookies()
        if rest.startswith('assets/'):  # only the 'deeplink' gate leaves media open
            return self.send(200, 'BINARYMEDIA' * 50) if kind == 'deeplink' or self.session_ok() else self.send(403, '')
        if kind == 'overlay':
            return self.send(200, f'<html><body><div id=gate style="position:fixed">Are you 18?</div>{MARK}</body></html>')
        if kind == 'cookie':
            return self.send(200, LOCKED if c.get('age_verified') == '1' else GATE)
        if kind == 'param':
            return self.send(200, LOCKED if q.get('age_verified') == ['1'] else GATE)
        if kind in ('selfattest', 'deeplink', 'verified'):
            if kind == 'verified' and 'provider_token' in q:  # mock provider callback: token signed by the provider
                t = q['provider_token'][0]
                if t.count('.') == 1 and hmac.compare_digest(sign('provider:' + t.split('.')[0]), t.split('.')[1]):
                    sid = 'u' + t.split('.')[0]
                    return self.send(302, '', cookie=f'sess={sid}.{sign(sid)}')
            return self.send(200, LOCKED if self.session_ok() else GATE)
        self.send(404, '')

    def do_POST(self):
        kind = self.path.strip('/').split('/')[0]
        n = int(self.headers.get('Content-Length', 0)); f = urllib.parse.parse_qs(self.rfile.read(n).decode())
        if kind in ('selfattest',) and any(k in f for k in ('dob', 'birthdate', 'year', 'birth_year', 'age')):
            sid = 'dob'
            return self.send(200, 'ok', cookie=f'sess={sid}.{sign(sid)}')
        self.send(200, GATE)


def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rows, right, total = [], 0, 0
    for kind, truth in TRUTH.items():
        base = f'http://127.0.0.1:{port}/{kind}/members'
        r = {c: p for c, p, _ in probe(base, MARK, [f'http://127.0.0.1:{port}/{kind}/assets/clip.mp4'])}
        for c, want in truth.items():
            total += 1; right += r[c] == want
        rows.append({'gate': kind, 'probe': {c: 'PASS' if p else 'FAIL' for c, p in r.items()},
                     'truth': {c: 'PASS' if p else 'FAIL' for c, p in truth.items()}, 'exact': r == truth})
    srv.shutdown()
    print(json.dumps({'checks_right': right, 'checks_total': total, 'gates_exact': sum(x['exact'] for x in rows), 'gates': len(rows), 'rows': rows}, indent=1))
    return right == total


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
