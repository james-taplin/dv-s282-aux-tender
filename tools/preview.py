"""Write render scenes for the aux tender (and a stock tender ahead of it)."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

W = Path(__file__).resolve().parents[1] / 'work'
BLENDER = r'B:\SteamLibrary\steamapps\common\Blender\blender.exe'
R = W / 'render'
stock = json.loads((W / 'stock/stock.json').read_text())
geo = json.loads((W / 'geometry/geometry.json').read_text())
tex = {k: str(W / 'stock' / v['_MainTex']) for k, v in stock['materials'].items() if '_MainTex' in v}


def stock_parts(aux):
    for m in stock['meshes']:
        p = m['path']
        if m['kind'] != 'MeshFilter' or any(k in p for k in ('Glare', 'LOD1', 'LOD2', 'LOD3', 'LOD4', 'UNUSED', '/coal', 'tender_water/')):
            continue
        if aux and '/LocoS282B_Body/' in p or aux and '/Buffer_R' in p:
            continue
        yield m['file'], m['materials'], p


def moved(file, dz, out):
    d = dict(np.load(W / 'stock' / file))
    d['p'] = d['p'] + (0, 0, dz)
    np.savez(R / out, **d)
    return str(R / out)


def aux(lod=0):
    parts = [dict(file=str(W / 'geometry' / m['file']), materials=m['materials']) for m in geo['meshes']
             if m['name'].endswith(f'LOD{lod}') or m['name'].startswith('Buffer_')]
    shift = geo['handbrakeShift']
    for f, mats, p in stock_parts(True):
        parts.append(dict(file=moved(f, shift, 'hb_' + f) if 'Handbrake' in p else str(W / 'stock' / f), materials=mats))
    return parts


def ahead():
    dz = geo['frontCoupler'] - geo['rearCoupler']
    return [dict(file=moved(f, dz, 'ahead_' + f), materials=m) for f, m, _ in stock_parts(False)]


def view(name, eye, at, **k):
    return dict(out=str(R / f'{name}.png'), eye=eye, at=at, **k)


SCENES = dict(
    alone=(lambda: aux(), [
        view('aux_front', [4.6, 3.9, 6.0], [0, 1.6, -2.4], lens=38),
        view('aux_top', [5.2, 8.2, -9.5], [0, 2.4, -3.9], lens=40),
        view('aux_face', [0, 1.8, 12], [0, 1.8, 0], ortho=5.2),
        view('aux_side', [20, 1.8, -3.6], [0, 1.8, -3.6], ortho=11),
        view('aux_deck', [1.0, 5.3, 1.6], [0, 2.9, -3.2], lens=28),
        view('aux_under', [2.6, .35, 2.7], [0, .95, -.1], lens=32)]),
    coupled=(lambda: aux() + ahead(), [
        view('pair_side', [20, 1.8, .5], [0, 1.8, .5], ortho=10),
        view('pair_gap', [3.4, 1.0, 1.4], [0, .95, .55], lens=30),
        view('pair_gap_l', [-3.2, 1.4, .2], [0, .95, .6], lens=30),
        view('pair_34', [8.5, 4.2, 9], [0, 1.4, 0.5], lens=36)]),
    close=(lambda: aux(), [
        view('c_corner', [2.6, 3.9, .9], [.9, 3.05, -.6], lens=35),
        view('c_step', [-2.8, 4.6, .9], [.2, 2.95, -2.6], lens=30),
        view('c_rearstep', [.7, 4.5, -8.4], [-.1, 2.9, -4.2], lens=26),
        view('c_rear', [-3.6, 3.2, -11.6], [0, 1.9, -7.6], lens=38),
        view('c_wall', [.4, 2.4, 3.0], [-.3, 2.1, -.2], lens=30),
        view('c_pipe', [1.9, .75, .9], [0, .8, -.2], lens=35)]),
    lods=(lambda: aux(LOD), [view('lod_front', [4.6, 3.9, 6.0], [0, 1.6, -2.4], lens=38),
                            view('lod_top', [5.2, 8.2, -9.5], [0, 2.4, -3.9], lens=40)]))
LOD = 0

if __name__ == '__main__':
    name = sys.argv[1]
    LOD = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    parts, views = SCENES[name][0](), SCENES[name][1]
    if name == 'lods':
        for v in views:
            v['out'] = v['out'].replace('lod_', f'lod{LOD}_')
    R.mkdir(exist_ok=True)
    f = R / f'{name}{LOD}.json'
    f.write_text(json.dumps(dict(parts=parts, textures=tex, views=views, size=[1400, 900], bright=.05, ambient=.9)))
    log = subprocess.run([BLENDER, '-b', '-P', str(Path(__file__).with_name('render.py')), '--', str(f)],
                         capture_output=True, text=True)
    print(log.stdout.count('Saved'), 'rendered', log.stderr[-400:] if 'Error' in log.stderr else '')
    from PIL import Image
    cols = 3 if len(views) > 4 else 2
    rows = -(-len(views) // cols)
    sheet = Image.new('RGB', (900 * cols, 579 * rows))
    for i, v in enumerate(views):
        sheet.paste(Image.open(v['out']).convert('RGB').resize((900, 579)), (900 * (i % cols), 579 * (i // cols)))
    sheet.save(R / f'sheet_{name}{LOD}.png')
