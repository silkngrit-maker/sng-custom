#!/usr/bin/env python3
"""Costruisce la versione offline (PWA, solo visualizzazione) del configuratore SnG.
Uso: python3 build.py <cartella raw scaricata> <cartella di uscita>
raw = page.html + files/ + urls.tsv + fonts/ (scaricati dalla pagina /pages/crea-il-tuo-pantalone).
"""
import sys, os, re, shutil, hashlib, json, datetime
from PIL import Image

RAW, OUT = sys.argv[1], sys.argv[2]
FILES = os.path.join(RAW, 'files')

def norm(u):
    u = u.replace('\\/', '/').replace('\\u0026', '&').replace('&amp;', '&').strip()
    u = re.sub(r'^https?:', '', u)
    if u.startswith('/') and not u.startswith('//'):
        u = '//silkngrit.com' + u
    return u

MAP = {}
for line in open(os.path.join(RAW, 'urls.tsv'), encoding='utf-8'):
    p = line.rstrip('\n').split('\t')
    if len(p) >= 3 and p[1] and p[2] == '200':
        MAP[norm(p[0])] = p[1]

used = {}
def local(u):
    f = MAP.get(norm(u))
    if not f:
        return None
    # nome pulito: senza hash davanti, se non crea conflitti
    name = re.sub(r'^[0-9a-f]{10}-', '', f)
    if name in used and used[name] != f:
        name = f
    used[name] = f
    return 'a/' + name

URL_RE = re.compile(r'(?:https?:)?(?:\\?/){2}(?:silkngrit\.com|cdn\.shopify\.com)[^"\'\s<>)]*')
missing = set()
def rewrite(text):
    def rep(m):
        u = m.group(0)
        l = local(u)
        if l is None:
            missing.add(u)
            return u
        return l
    return URL_RE.sub(rep, text)

page = open(os.path.join(RAW, 'page.html'), encoding='utf-8').read()
lines = page.split('\n')

# 1) sezione configuratore + "fase indietro"
start = next(i for i, l in enumerate(lines) if 'shopify-section-template' in l and '__configuratore' in l)
end = next(i for i in range(start, len(lines)) if lines[i].strip() == '</main>' and i > start + 300)
sec = '\n'.join(lines[start:end])

# 2) variabili del tema (<style data-shopify> nel head)
m = re.search(r'<style data-shopify>.*?</style>', page, re.S)
theme_vars = m.group(0)

# --- togliere quello che serve solo online ---
# caratteri Google: sostituiti dal file locale
sec = re.sub(r'<link rel="preconnect"[^>]*>\s*', '', sec)
sec = re.sub(r'<link href="https://fonts\.googleapis\.com[^>]*>\s*', '', sec)
# avviso evento con data
sec = re.sub(r'<p class="cfg-avviso".*?</p>\s*', '', sec, flags=re.S)
# link a Instagram -> testo semplice
sec = re.sub(r'<a href="https://www\.instagram\.com[^"]*"[^>]*>(.*?)</a>', r'\1', sec)
# freccia "torna al sito"
sec = re.sub(r'<a class="cfg__back".*?</a>', '', sec, flags=re.S)
sec = sec.replace('<span class="cfg-send__t">Salva e inviaci il tuo pantalone</span>', '<span class="cfg-send__t">Invia il tuo pantalone</span>')
assert 'Invia il tuo pantalone</span>' in sec
assert 'data-cfg-save' in sec and 'id="cfg-share"' in sec

sec = rewrite(sec)
theme_vars = rewrite(theme_vars)

css_files = {}
for name in ['base.css', 'sng-tokens.css']:
    cand = [v for v in MAP.values() if v.endswith('-' + name)]
    css_files[name] = cand[0]

os.makedirs(os.path.join(OUT, 'a'), exist_ok=True)

# sng-cfg.js / sng-cfg.css / altri file: copia dei file usati
for name, f in list(used.items()):
    shutil.copy(os.path.join(FILES, f), os.path.join(OUT, 'a', name))
for name, f in css_files.items():
    shutil.copy(os.path.join(FILES, f), os.path.join(OUT, 'a', name))
    used[name] = f

# sng-cfg.js compatibile con iPad vecchi (vedi legacy.py)
import subprocess as _sp
_here = os.path.dirname(os.path.abspath(__file__))
_sp.run([sys.executable, os.path.join(_here, 'legacy.py'), os.path.join(OUT, 'a', 'sng-cfg.js'),
         os.environ.get('ESBUILD', os.path.join(_here, 'tools', 'node_modules', '.bin', 'esbuild'))], check=True)

# sng-cfg.css alla radice: le immagini messe in variabili CSS (--silk) vengono lette rispetto al foglio di stile
shutil.move(os.path.join(OUT, 'a', 'sng-cfg.css'), os.path.join(OUT, 'sng-cfg.css'))
sec = sec.replace('"a/sng-cfg.css"', '"sng-cfg.css"')
assert '"sng-cfg.css"' in sec

# caratteri
os.makedirs(os.path.join(OUT, 'fonts'), exist_ok=True)
fc = open(os.path.join(RAW, 'fonts', 'fonts.css'), encoding='utf-8').read()
for fn in os.listdir(os.path.join(RAW, 'fonts')):
    if fn.endswith('.woff2'):
        shutil.copy(os.path.join(RAW, 'fonts', fn), os.path.join(OUT, 'fonts', fn))
open(os.path.join(OUT, 'fonts', 'fonts.css'), 'w', encoding='utf-8').write(fc)
# caratteri del tema citati nelle variabili (Amiri ecc.)

# controllo: url rimasti verso il negozio nei css copiati
for name in list(used):
    if name.endswith('.css'):
        p = os.path.join(OUT, 'a', name)
        if not os.path.exists(p): continue
        t = open(p, encoding='utf-8').read()
        t2 = re.sub(r'url\(\s*["\']?\./sparkle\.gif["\']?\s*\)', 'none', t)
        open(p, 'w', encoding='utf-8').write(t2)

# --- icone ---
logo = Image.open(os.path.join(FILES, next(v for v in MAP.values() if v.endswith('logo_scritta.png') and Image.open(os.path.join(FILES, v)).size[0] == 800))).convert('RGBA')
logo = logo.crop(logo.getbbox())
BG = (11, 9, 7, 255)
def icon(size, pad):
    im = Image.new('RGBA', (size, size), BG)
    w = int(size * (1 - 2 * pad)); h = int(logo.height * w / logo.width)
    lg = logo.resize((w, h), Image.LANCZOS)
    im.alpha_composite(lg, ((size - w) // 2, (size - h) // 2))
    return im.convert('RGB')
os.makedirs(os.path.join(OUT, 'icons'), exist_ok=True)
icon(192, .12).save(os.path.join(OUT, 'icons', 'icon-192.png'))
icon(512, .12).save(os.path.join(OUT, 'icons', 'icon-512.png'))
icon(512, .2).save(os.path.join(OUT, 'icons', 'icon-maskable-512.png'))
icon(180, .1).save(os.path.join(OUT, 'icons', 'apple-touch-icon.png'))

manifest = {
    "name": "S'N'G · Crea il tuo pantalone",
    "short_name": "S'N'G Custom",
    "description": "Configuratore Silk'n'Grit: denim, seta e ricamo. Funziona anche senza internet.",
    "lang": "it",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "orientation": "any",
    "background_color": "#0b0907",
    "theme_color": "#0b0907",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
    ]
}
json.dump(manifest, open(os.path.join(OUT, 'manifest.webmanifest'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

OFFLINE_CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'offline.css'), encoding='utf-8').read()
OFFLINE_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'offline.js'), encoding='utf-8').read()

html = f'''<!doctype html>
<html class="js" lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>S'N'G · Crea il tuo pantalone</title>
<meta name="description" content="Configuratore Silk'n'Grit: scegli denim, seta e ricamo. Funziona anche senza internet.">
<meta name="theme-color" content="#0b0907">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="apple-mobile-web-app-title" content="S'N'G Custom">
<link rel="manifest" href="manifest.webmanifest">
<script>/* strumento "Inquadra la seta" sempre attivo nell'app offline */try{{localStorage.setItem('sng-inquadra','1')}}catch(e){{}}</script>
<link rel="icon" href="icons/icon-192.png">
<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
{theme_vars}
<link rel="stylesheet" href="a/base.css">
<link rel="stylesheet" href="a/sng-tokens.css">
<link rel="stylesheet" href="fonts/fonts.css">
<style>
{OFFLINE_CSS}
</style>
</head>
<body class="gradient sng-offline">
<main id="MainContent" class="content-for-layout" role="main">
{sec}
</main>
<div class="off-update" id="off-update" hidden><span>Nuova versione disponibile</span><button type="button" id="off-update-go">Aggiorna</button></div>
<script>
{OFFLINE_JS}
</script>
</body>
</html>
'''
# iPad vecchi (Safari < 14.1): "inset" non esiste -> aggiungo top/right/bottom/left
def _inset(m):
    v = m.group(2).strip().split()
    t, r, b, l = (v * 4)[:1] * 4 if len(v) == 1 else (v[0], v[1], v[0], v[1]) if len(v) == 2 else (v[0], v[1], v[2], v[1]) if len(v) == 3 else v[:4]
    return f"{m.group(1)}top:{t};right:{r};bottom:{b};left:{l};inset:{m.group(2).strip()}{m.group(3)}"
_INSET = re.compile(r'(^|[;{\s])inset:\s*([^;}!]+?)\s*(;|})', re.M)
def legacy_css(t):
    return _INSET.sub(_inset, t)
html = legacy_css(html)
for _f in [os.path.join(OUT, 'sng-cfg.css')] + [os.path.join(OUT, 'a', n) for n in os.listdir(os.path.join(OUT, 'a')) if n.endswith('.css')]:
    _t = open(_f, encoding='utf-8').read(); open(_f, 'w', encoding='utf-8').write(legacy_css(_t))
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)

# --- service worker con elenco di tutti i file ---
allfiles = []
for root, _, fs in os.walk(OUT):
    for f in fs:
        rel = os.path.relpath(os.path.join(root, f), OUT).replace(os.sep, '/')
        if rel in ('sw.js', 'version.json', '_headers', 'netlify.toml') or rel.startswith('.'):
            continue
        allfiles.append(rel)
allfiles.sort()
h = hashlib.sha256()
for rel in allfiles:
    h.update(rel.encode()); h.update(open(os.path.join(OUT, rel), 'rb').read())
ver = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d') + '-' + h.hexdigest()[:8]
SW = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sw.template.js'), encoding='utf-8').read()
SW = SW.replace('__VERSION__', ver).replace('__FILES__', json.dumps(['./'] + allfiles, indent=1))
open(os.path.join(OUT, 'sw.js'), 'w', encoding='utf-8').write(SW)
json.dump({"version": ver, "files": len(allfiles)}, open(os.path.join(OUT, 'version.json'), 'w'))
# intestazioni per Netlify / Cloudflare Pages: sw.js e index.html mai in cache del browser
open(os.path.join(OUT, '_headers'), 'w').write('/sw.js\n  Cache-Control: no-cache\n/index.html\n  Cache-Control: no-cache\n/\n  Cache-Control: no-cache\n/manifest.webmanifest\n  Content-Type: application/manifest+json\n')

size = sum(os.path.getsize(os.path.join(OUT, f)) for f in allfiles)
print('versione', ver, 'file', len(allfiles), 'MB', round(size / 1e6, 1))
if missing:
    print('URL NON TROVATI:', *sorted(missing), sep='\n  ')
