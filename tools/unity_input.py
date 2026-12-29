"""Write what the Unity build reads: indexed meshes plus the stock positions,
taken from work/geometry (new shapes) and work/stock (unchanged game parts)."""
import json
import struct
from pathlib import Path

import numpy as np

W = Path(__file__).resolve().parents[1] / 'work'
OUT = W / 'unity'
stock = json.loads((W / 'stock/stock.json').read_text())
geo = json.loads((W / 'geometry/geometry.json').read_text())
nodes = stock['nodes']
EXT = 'LocoS282B_ExternalInteractables/'
HATCH = EXT + 'TenderShaft/C_TenderShaft'
SCALER = EXT + 'Coal&Water/I_TenderWater/tender_water_scaler'
meshes = []


def write(source, name, materials, local=None):
    """local: world matrix of the part's new parent; vertices move into its space."""
    d = np.load(source)
    p, n, uv = d['p'], d['n'], d['uv']
    if local is not None:
        inverse = np.linalg.inv(local)
        p = p @ inverse[:3, :3].T + inverse[:3, 3]
        n = n @ local[:3, :3]
        n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    sections = [d[k] for k in sorted(k for k in d.files if k[0] == 't' and k[1:].isdigit())]
    with (OUT / f'{name}.bin').open('wb') as f:
        f.write(struct.pack('<ii', len(p), len(sections)))
        f.write(np.hstack((p, n, uv)).astype('<f4').tobytes())
        for t in sections:
            f.write(struct.pack('<i', t.size))
            f.write(t.astype('<i4').tobytes())
    meshes.append(dict(name=name, materials=materials))


def native(path, kind='MeshFilter'):
    return next(m for m in stock['meshes'] if m['path'] == path and m['kind'] == kind)


def pose(path, parent=None):
    n = nodes[path]
    return dict(name=path.rsplit('/', 1)[1], position=n['localPosition'], rotation=n['localRotation'],
                center=n.get('box', {}).get('center', [0, 0, 0]), size=n.get('box', {}).get('size', [0, 0, 0]))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for m in geo['meshes']:
        write(W / 'geometry' / m['file'], m['name'], m['materials'])
    at = np.array(nodes[HATCH]['matrix'])
    for lod, path in enumerate((HATCH + '/model', HATCH + '/model/s282_tender_shaft_LOD1')):
        m = native(path)
        write(W / 'stock' / m['file'], f'hatch_LOD{lod}', m['materials'], at)
    m = native('LocoS282B/LocoS282B_Headlights/RearSide/ext headlights_glass_R')
    write(W / 'stock' / m['file'], 'lamp_glass', m['materials'])
    # The stock scaler rests at zero height; read the water surface about its origin.
    scaler = np.eye(4)
    scaler[:3, 3] = nodes[SCALER]['position']
    m = native(SCALER + '/tender_water')
    write(W / 'stock' / m['file'], 'tender_water', m['materials'], scaler)

    (OUT / 'FloatRod.png').write_bytes((W / 'geometry/FloatRod.png').read_bytes())
    x0, x1, y0, y1, z0, z1 = geo['beam']
    half, crown = geo['pocket']

    def block(a, b, low):
        # Solid parts of the beam. The pocket stays open: the game looks for the
        # next car along a ray through it, and must not find this car instead.
        return dict(name='Oak beam', position=[0, 0, 0], rotation=[0, 0, 0, 1],
                    center=[(a + b) / 2, (low + y1) / 2, (z0 + z1) / 2], size=[b - a, y1 - low, z1 - z0])

    shift = geo['handbrakeShift']
    brake = pose(EXT + 'HandbrakeEU3-TenderOverride')
    brake['position'] = [*brake['position'][:2], brake['position'][2] + shift]
    boxes = [pose(p) for p in nodes if p.startswith(HATCH + '/colliders/') and 'box' in nodes[p]]
    ladders = [dict(pose(p), size=nodes[p]['localScale']) for p in nodes
               if p.startswith('LocoS282B/[colliders]/[walkable]/Ladders/Ladder') and p.count('/') == 4]
    assert len(boxes) == 7 and len(ladders) == 3, (len(boxes), len(ladders))
    (OUT / 'build.json').write_text(json.dumps(dict(
        meshes=meshes, front=geo['frontCoupler'], rear=geo['rearCoupler'], mid=geo['mid'],
        capacity=np.floor(geo['volume'] / 1000) * 1000,
        handbrake=brake, brakeRelease=pose(EXT + 'BrakeCylinderRelease'),
        hatch=pose(HATCH) | dict(position=nodes[HATCH]['position']), hatchBoxes=boxes,
        hatchBlocker=pose(HATCH + '/WaterRefillBlocker'), ladders=ladders,
        water=nodes[SCALER]['position'], beamFace=z1, stroke=geo['stroke'],
beams=[block(x0, -half, y0), block(half, x1, y0), block(-half, half, crown)]), indent=1))
    print(f'{len(meshes)} meshes, capacity {np.floor(geo["volume"] / 1000) * 1000:.0f} L')


if __name__ == '__main__':
    main()
