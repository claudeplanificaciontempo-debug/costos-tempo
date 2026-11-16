# -*- coding: utf-8 -*-
"""Arma la lista de precios de todo lo costeado, CON las fotos.

Para que funcione, la sesion tiene que correr en el entorno "costos-tempo",
que es el unico que deja alcanzar el servidor donde viven las fotos
(oepsutldxratrvozpulq.supabase.co). En el entorno Default esta bloqueado.

Uso:  python3 armar_lista_con_fotos.py <respaldo.json> <salida.pdf>
El respaldo es el archivo Costos_TEMPO_respaldo_AAAA-MM-DD.json del zip semanal.
"""
import json, sys, os, html, base64, urllib.request, concurrent.futures, subprocess, io

def costo(f, MAT, CEN):
    t = 0.0
    for l in (f.get('lines') or []):
        m = MAT.get(l.get('c'))
        if not m: continue
        p = l['p'] if (m.get('k') == 'srv' and l.get('p') is not None) else (m.get('p') or 0)
        t += float(l.get('q') or 0) * (1 + float(l.get('d') or 0)/100) * float(p)
    for k, s in (f.get('cen') or {}).items():
        c = CEN.get(k)
        if not c or not s or not s.get('on') or not s.get('val'): continue
        v = float(s['val']); tt = float(c.get('tD') or 0) + float(c.get('tI') or 0)
        t += (v/1000)*tt if c.get('base') == 'punt' else v*tt
    return t

def precios(f, MAT, CEN):
    c = costo(f, MAT, CEN); pl = f.get('pl') or []
    pct = lambda p: float(p.get('pct') if p.get('man') == 'pct' and p.get('pct') is not None else (p.get('meta') or 0))
    up  = lambda p: float(p.get('up')  if p.get('man') == 'up'  and p.get('up')  is not None else (p.get('mas')  or 0))
    def base():
        if not pl: return 0.0
        b = pl[0]
        if b.get('man') == 'pvp': return float(b.get('pvp') or 0)
        q = pct(b); return 0.0 if q >= 100 else c/(1-q/100)
    out = []
    for p in pl:
        if p.get('modo') == 'sobrebase':
            out.append(float(p.get('pvp') or 0) if p.get('man') == 'pvp' else base()*(1+up(p)/100))
        elif p.get('man') == 'pvp':
            out.append(float(p.get('pvp') or 0))
        else:
            q = pct(p); out.append(0.0 if q >= 100 else c/(1-q/100))
    return c, out

def bajar(args):
    ref, url = args
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            d = r.read()
        tipo = 'image/webp' if url.lower().endswith('.webp') else 'image/jpeg'
        return ref, 'data:%s;base64,%s' % (tipo, base64.b64encode(d).decode())
    except Exception as e:
        print('  sin foto', ref, e)
        return ref, ''

def main(respaldo, salida):
    R = json.load(open(respaldo, encoding='utf-8'))
    MAT = {m.get('c'): m for m in R['CAT']}
    CEN = {c['id']: c for c in R['CEN']}
    F = R['FICHAS']
    filas = []
    for x in R['REFS']:
        if x.get('arch'): continue
        r = x.get('r'); f = F.get(r)
        if not f or not (f.get('saved') and not f.get('edit')): continue
        c, px = precios(f, MAT, CEN)
        filas.append(dict(ref=r, nom=x.get('n',''), marca=x.get('marca',''), dep=x.get('dep',''),
                          cat=x.get('cat','') or '(sin categoria)', sub=x.get('sub',''),
                          col=x.get('col',''), ver='v'+str(f.get('ver','1')), costo=c, px=px))
    filas.sort(key=lambda z: (z['cat'], z['sub'], z['ref']))
    print(len(filas), 'referencias costeadas · bajando fotos...')
    pend = [(z['ref'], R['FOTO'][z['ref']]) for z in filas if R['FOTO'].get(z['ref'])]
    fotos = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for ref, d in ex.map(bajar, pend):
            if d: fotos[ref] = d
    print('fotos bajadas:', len(fotos), 'de', len(pend))
    e = lambda s: html.escape(str(s))
    g = {}
    for f in filas: g.setdefault(f['cat'], []).append(f)
    cuerpo = []
    for cat in sorted(g):
        v = g[cat]
        cuerpo.append('<tr class="cat"><td colspan="8">%s <span>· %d estilo%s</span></td></tr>'
                      % (e(cat), len(v), '' if len(v) == 1 else 's'))
        for f in v:
            ch = ' · '.join([x for x in [f['marca'], f['dep'], f['cat'], f['sub'], f['col'], f['ver']] if x])
            im = ('<img src="%s">' % fotos[f['ref']]) if f['ref'] in fotos else '<div class="nof">sin foto</div>'
            cuerpo.append('<tr><td class="ft">%s</td><td class="l"><div class="nm">%s</div>'
                          '<div class="rf">%s</div><div class="ch">%s</div></td>%s<td class="co">$%s</td></tr>'
                          % (im, e(f['nom']), e(f['ref']), e(ch),
                             ''.join('<td class="px">$%s</td>' % format(x, ',.2f') for x in f['px']),
                             format(f['costo'], ',.2f')))
    tot = len(filas); prom = sum(f['px'][0] for f in filas)/tot if tot else 0
    fecha = os.path.basename(respaldo).replace('Costos_TEMPO_respaldo_', '').replace('.json', '')
    doc = CSS % dict(cuerpo=''.join(cuerpo), tot=tot, prom=format(prom, ',.2f'), fecha=fecha)
    tmp = salida + '.html'
    io.open(tmp, 'w', encoding='utf-8').write(doc)
    js = """const {chromium}=require('/opt/node22/lib/node_modules/playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file://%s');
await p.pdf({path:'%s',format:'A4',landscape:true,printBackground:true,displayHeaderFooter:true,
 headerTemplate:'<div></div>',
 footerTemplate:'<div style="width:100%%;font-size:7.5px;color:#8a7a7e;padding:0 11mm;text-align:right">Pagina <span class="pageNumber"></span> de <span class="totalPages"></span></div>',
 margin:{top:'11mm',bottom:'11mm',left:'11mm',right:'11mm'}});
await b.close();})();""" % (os.path.abspath(tmp), os.path.abspath(salida))
    subprocess.run(['node', '-e', js], check=True)
    os.remove(tmp)
    print('listo:', salida)

CSS = '''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Lista de precios</title><style>
@page{size:A4 landscape;margin:11mm}
*{box-sizing:border-box;margin:0;padding:0}
body{font:11px Inter,Arial,Helvetica,sans-serif;color:#222}
h1{font-size:17px;color:#6b2434}
.hd{display:flex;align-items:baseline;gap:14px;border-bottom:2px solid #9c3b4e;padding-bottom:7px;margin-bottom:5px}
.hd .s{font-size:11px;font-weight:700;color:#6b2434}
.hd .d{margin-left:auto;font-size:9.5px;color:#8a7a7e}
.leg{font-size:9px;color:#8a7a7e;margin-bottom:9px}
table{width:100%%;border-collapse:collapse}
thead th{font-size:8.5px;letter-spacing:.07em;text-transform:uppercase;color:#6b2434;font-weight:700;
 background:#f7eff0;border-bottom:1px solid #e6dcdd;padding:6px 7px;text-align:right}
thead th.l{text-align:left} thead{display:table-header-group}
td{padding:4px 7px;border-bottom:1px solid #f0e9ea;text-align:right;vertical-align:middle}
td.l{text-align:left} tr{break-inside:avoid;page-break-inside:avoid}
td.ft{width:42px;padding:3px 5px}
td.ft img{width:36px;height:46px;object-fit:cover;border-radius:3px;display:block;background:#f7eff0}
td.ft .nof{width:36px;height:46px;border-radius:3px;background:#f7eff0;color:#b9a7ab;
 font-size:6.5px;display:flex;align-items:center;justify-content:center;text-align:center}
tr.cat td{background:#f7eff0;font-size:9.5px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;
 color:#6b2434;padding:6px 7px;text-align:left}
tr.cat span{font-weight:600;color:#8a7a7e;letter-spacing:0;text-transform:none}
.nm{font-size:11px;font-weight:700;color:#31262a;line-height:1.25}
.rf{display:inline-block;margin-top:2px;font-size:9px;font-weight:700;color:#6b2434;background:#f0dfe2;border-radius:4px;padding:1px 6px}
.ch{font-size:8.5px;color:#9d8b8f;margin-top:2px}
.px{font-weight:700;font-size:11.5px;white-space:nowrap}
.co{color:#8a7a7e;font-size:10px;white-space:nowrap}
.pie{margin-top:10px;font-size:8.5px;color:#8a7a7e;text-align:right}
</style></head><body>
<div class="hd"><h1>Lista de precios · TEMPO</h1><span class="s">Todo lo costeado</span>
 <span class="d">%(fecha)s · %(tot)d referencias con el costo cerrado</span></div>
<div class="leg">FC Fashion Club (Ecuador) · AD Aero Dep (Ecuador) · JFC JL Fashion Club (Colombia) · P Price (Ecuador) · OC Otros clientes (Ecuador). Precios en USD por prenda. La ultima columna es el costo interno.</div>
<table><thead><tr><th class="l"></th><th class="l">Producto</th><th>FC USD</th><th>AD USD</th><th>JFC USD</th><th>P USD</th><th>OC USD</th><th>Costo</th></tr></thead>
<tbody>%(cuerpo)s</tbody></table>
<div class="pie">TEMPOCODECA S.A. · %(tot)d referencias · precio promedio Fashion Club $%(prom)s</div>
</body></html>'''

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__); sys.exit(1)
    main(sys.argv[1], sys.argv[2])
