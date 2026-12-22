import sys, re, os, html, hashlib, subprocess, shutil, tempfile, json
from urllib.parse import urljoin, urlsplit, unquote
from concurrent.futures import ThreadPoolExecutor

RAW = sys.argv[1]; TMP = sys.argv[2]
FILES = os.path.join(RAW, 'files')
BASE = 'https://silkngrit.com/pages/crea-il-tuo-pantalone'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
SL = r'(?:\\?/|\\u002[fF])'
BODY = r'(?:[^\s"\'<>()`\\]|\\/|\\u00[0-9a-fA-F]{2})*'
URL_RE = re.compile(
    r'(?:(?:https?:|https?\\u003[aA])?' + SL + SL + r'(?:www\.)?silkngrit\.com' + SL + r'cdn' + SL + BODY +
    r'|(?:https?:|https?\\u003[aA])?' + SL + SL + r'cdn\.shopify\.com' + SL + BODY +
    r'|(?<![\w.\-:/\\])' + SL + r'cdn' + SL + BODY + r')')
CSS_RE = re.compile(r'url\(\s*["\']?([^"\')\s]+)["\']?\s*\)|@import\s+["\']([^"\']+)["\']')
OTHER_RE = re.compile(r'(?:https?:)?(?:\\?/){2}([a-z0-9.\-]+\.[a-z]{2,})(?:\\?/)', re.I)

def clean(raw):
    """Trim a raw match to the URL proper; returns (raw_trimmed, normalized)."""
    s = raw
    # cut at html-escaped or unicode-escaped terminators, keeping the raw spelling
    m = re.search(r'&quot;|&#34;|&#39;|&#x27;|&lt;|&gt;|\\u0022|\\u0027|\\u003[cCeE]|,https?:|,//', s)
    if m: s = s[:m.start()]
    s = s.rstrip('.,;:|\\')
    n = re.sub(r'\\u([0-9a-fA-F]{4})', lambda k: chr(int(k.group(1), 16)), s).replace('\\/', '/')
    n = html.unescape(n)
    return s, n

def absolute(n, base=BASE):
    if n.startswith('//'): return 'https:' + n
    if n.startswith('/'): return 'https://silkngrit.com' + n
    return n

def skip_reason(u):
    if re.search(r'[{}$\[\]]|%s|%d|\*', u): return 'template'
    p = urlsplit(u).path
    if p.endswith('/') or p in ('', '/cdn', '/cdn/shop'): return 'not-a-file'
    return None

def local_name(u):
    b = unquote(os.path.basename(urlsplit(u).path)) or 'index'
    b = re.sub(r'[^A-Za-z0-9._-]+', '_', b)[-90:]
    return hashlib.sha1(u.encode()).hexdigest()[:10] + '-' + b

def fetch(u):
    name = local_name(u)
    dst = os.path.join(FILES, name)
    fd, t = tempfile.mkstemp(dir=TMP); os.close(fd)
    r = subprocess.run(['curl', '-sS', '-L', '--compressed', '-A', UA, '--retry', '3', '--retry-delay', '2',
                        '--connect-timeout', '20', '--max-time', '180', '-o', t,
                        '-w', '%{http_code}\t%{content_type}\t%{url_effective}', u],
                       capture_output=True, text=True)
    parts = (r.stdout.split('\t') + ['', '', ''])[:3]
    code, ctype, final = parts
    if r.returncode != 0: code = code if code not in ('', '000') else 'curl-%d' % r.returncode
    if code == '200':
        shutil.move(t, dst); size = os.path.getsize(dst)
        return dict(url=u, name=name, status=code, bytes=size, ctype=ctype, final=final or u)
    os.remove(t)
    return dict(url=u, name='', status=code, bytes=0, ctype=ctype, final=final or u, err=r.stderr.strip()[:200])

def scannable(res):
    p = urlsplit(res['url']).path.lower()
    return p.endswith(('.js', '.mjs', '.css', '.json')) or re.search(r'css|javascript|json', res['ctype'] or '', re.I)

def scan(text, is_css, base):
    found = []   # (raw, absolute)
    for m in URL_RE.finditer(text):
        s, n = clean(m.group(0))
        if len(n) > 12: found.append((s, absolute(n)))
    if is_css:
        for m in CSS_RE.finditer(text):
            r = m.group(1) or m.group(2)
            if r.startswith(('data:', '#', 'about:')): continue
            found.append((r, urljoin(base, html.unescape(r))))
    return found

results = {}     # abs url -> result
orig = {}        # raw spelling -> abs url
refs = set()     # (source, raw, abs)
others = {}
skipped = {}
def ingest(found, src):
    new = set()
    for raw, u in found:
        orig.setdefault(raw, u); refs.add((src, raw, u))
        why = skip_reason(u)
        if why: skipped[u] = why; continue
        if u not in results: new.add(u)
    return new

page = open(os.path.join(RAW, 'page.html'), encoding='utf-8', errors='replace').read()
todo = ingest(scan(page, False, BASE), 'page.html')
for m in OTHER_RE.finditer(page):
    h = m.group(1).lower(); others[h] = others.get(h, 0) + 1
level = 0
while todo:
    level += 1
    print(f'level {level}: {len(todo)} urls', flush=True)
    with ThreadPoolExecutor(6) as ex:
        out = list(ex.map(fetch, sorted(todo)))
    nxt = set()
    for r in out:
        results[r['url']] = r
    for r in out:
        if r['status'] == '200' and scannable(r):
            t = open(os.path.join(FILES, r['name']), encoding='utf-8', errors='replace').read()
            is_css = urlsplit(r['url']).path.lower().endswith('.css') or 'css' in (r['ctype'] or '')
            nxt |= ingest(scan(t, is_css, r['final']), r['name'])
    todo = {u for u in nxt if u not in results}

with open(os.path.join(RAW, 'urls.tsv'), 'w', encoding='utf-8') as f:
    for raw, u in sorted(orig.items()):
        if u in results:
            r = results[u]; f.write(f"{raw}\t{r['name']}\t{r['status']}\t{r['bytes']}\n")
        else:
            f.write(f"{raw}\t\tskipped:{skipped.get(u,'?')}\t0\n")
with open(os.path.join(RAW, 'urls-sources.tsv'), 'w', encoding='utf-8') as f:
    for src, raw, u in sorted(refs): f.write(f"{src}\t{raw}\t{u}\n")
ok = [r for r in results.values() if r['status'] == '200']
bad = [r for r in results.values() if r['status'] != '200']
json.dump(dict(other_hosts_in_page=others, failed=bad, skipped=skipped), open(os.path.join(RAW, 'crawl-report.json'), 'w'), indent=1)
print('TOTAL files', len(ok), 'MB %.1f' % (sum(r['bytes'] for r in ok) / 1e6), 'failed', len(bad), 'skipped', len(skipped), 'levels', level)
