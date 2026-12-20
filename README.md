# agegate-check

Deterministic black-box checks on a website's age gate. No AI, no real content viewed: the probe only tests whether a harmless marker string (something you know appears only past the gate) reaches a visitor who never proved an age.

**Gap line:** a typed birthday is the only check on many age gates. In Texas, one minor through can cost up to $250,000 on top of $10,000 per day (HB 1181, upheld by the U.S. Supreme Court in *Free Speech Coalition v. Paxton*, 2025).

## Checks
| Check | FAIL means |
|---|---|
| overlay | the gated page is in the raw HTML; a JS overlay is the only gate |
| cookie | a cookie the visitor sets for themselves (`age_verified=1`, `over18=1`, ...) opens it |
| param | a query parameter (`?age_verified=1`, ...) opens it |
| deeplink | protected media answers 200 to a fresh visitor |
| selfattest | a POSTed date of birth alone opens it |

```
python3 agegate_probe.py https://your-site/members --marker "members-area" --asset https://your-site/media/x.mp4
```

## Bench (bench.py, results.json)
Six synthetic gates built the way gates are commonly built (overlay, client cookie, URL flag, typed birthday, open media folder, provider-verified session). Ground truth is known per gate.

**30/30 checks right · 6/6 gates exact:** the five bypassable patterns each FAIL exactly the check that bypasses them; the provider-verified gate passes all five.

`python3 bench.py` reproduces it in ~2 s (stdlib + curl).

## Test run
48-hour test run on your gate: $500 · one-week audit (gate + 48-hour takedown path under the TAKE IT DOWN Act + state-by-state matrix): $5,000. https://agegate-check.gt40.workers.dev

Grasstree LLC. Facts and deterministic checks, not legal advice. Run it only on sites you operate or are authorized to test.
