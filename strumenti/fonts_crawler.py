import sys, re, os, html, hashlib, subprocess
RAW = sys.argv[1]; F = os.path.join(RAW, 'fonts'); os.makedirs(F, exist_ok=True)
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
page = open(os.path.join(RAW, 'page.html'), encoding='utf-8', errors='replace').read()
raws = re.findall(r'(?:https?:)?(?:\\?/){2}fonts\.googleapis\.com(?:\\?/)[^"\'<>\s)`]+', page)
urls = []
for r in raws:
    u = html.unescape(r.replace('\\/', '/').replace('\\u0026', '&'))
    if u.startswith('//'): u = 'https:' + u
    if u not in urls: urls.append(u)
def get(u, out):
    r = subprocess.run(['curl','-sS','-L','--compressed','-A',UA,'--retry','3','--max-time','120','-o',out,'-w','%{http_code}',u],capture_output=True,text=True)
    return r.stdout
allcss = []; fails = []; n_font = 0; seen = {}
for i, u in enumerate(urls, 1):
    p = os.path.join(F, f'{i}.css')
    code = get(u, p)
    print(code, u)
    if code != '200': fails.append((code, u)); continue
    css = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(f'/* {u.replace("*/","")} */\n' + css)
    def rep(m):
        global n_font
        fu = m.group(1).strip('"\'')
        if fu not in seen:
            name = hashlib.sha1(fu.encode()).hexdigest()[:10] + '-' + re.sub(r'[^A-Za-z0-9._-]+', '_', os.path.basename(fu))[-60:]
            c = get(fu, os.path.join(F, name))
            if c != '200': fails.append((c, fu))
            else: n_font += 1
            seen[fu] = name
        return f'url({seen[fu]})'
    allcss.append(f'/* {u.replace("*/","")} */\n' + re.sub(r'url\(([^)]+)\)', rep, css))
open(os.path.join(F, 'fonts.css'), 'w', encoding='utf-8').write('\n'.join(allcss))
print('css', len(urls), 'fontfiles', n_font, 'fails', fails)
