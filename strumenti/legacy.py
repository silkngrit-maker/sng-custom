"""Rende sng-cfg.js compatibile con iPad/iPhone più vecchi (iOS 12-14) e con l'app offline:
- niente await al livello principale (iOS 15+): tutto il codice va dentro una funzione async
- createImageBitmap (iOS 15+): se manca o fallisce, si usa un normale <img> (per i file) o la tela stessa
- fmtUrl: ai file locali dell'app non si aggiunge ?format= (la cache offline li conosce senza)
- sintassi nuova (?., ??, ??=, ecc.) riscritta da esbuild per Safari 12."""
import sys, subprocess, os
src, esbuild = sys.argv[1], sys.argv[2]
js = open(src, encoding='utf-8').read()

old = 'fmtUrl=src=>{const s=String(src),path='
assert js.count(old) == 1, 'fmtUrl cambiato: controllare'
js = js.replace(old, 'fmtUrl=src=>{const s=String(src);if(!/^(https?:)?\\/\\//.test(s))return s;const path=')

poly = ('const __nativeCIB=typeof window.createImageBitmap==="function"?window.createImageBitmap.bind(window):null;'
        'const createImageBitmap=async(x,o)=>{if(__nativeCIB){try{return await __nativeCIB(x,o)}catch(e){}}'
        'if(typeof Blob!=="undefined"&&x instanceof Blob){return await new Promise((ok,ko)=>{const u=URL.createObjectURL(x),im=new Image;'
        'im.onload=()=>{URL.revokeObjectURL(u);ok(im)};im.onerror=()=>{URL.revokeObjectURL(u);ko(new Error("img"))};im.src=u})}'
        'return x};\n')
js = '(async()=>{\n' + poly + js + '\n})().catch(e=>{console.error(e)});\n'
tmp = src + '.tmp.js'
open(tmp, 'w', encoding='utf-8').write(js)
subprocess.run([esbuild, tmp, '--target=safari12', '--minify-whitespace', '--outfile=' + src, '--allow-overwrite', '--log-level=warning', '--supported:destructuring=true'], check=True)
os.remove(tmp)
print('sng-cfg.js compatibile Safari 12 + offline')
