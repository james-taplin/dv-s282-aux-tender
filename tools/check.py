"""Check the exported car against what the game, Car Loader and Car Changer need.

check.py [mod folder]   (default: build/pack)
"""
import json
import sys
from pathlib import Path

import UnityPy

ROOT = Path(__file__).resolve().parent.parent
FOLDER = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'build/pack'
ID = 'S282_AuxTender'
spec = json.loads((ROOT / 'work/unity/build.json').read_text())
env = UnityPy.load(str(FOLDER / 'ccl_bundle'))


class Node:
    def __init__(self, go, at=(0, 0, 0)):
        self.name, self.active, self.children, self.parts = go.m_Name, go.m_IsActive, {}, []
        transform = None
        for c in go.m_Component:
            part = c.component if hasattr(c, 'component') else c[1]
            if part.type.name == 'Transform':
                transform = part.read()
            else:
                self.parts.append((part.type.name, part))
        p = transform.m_LocalPosition
        self.local = (p.x, p.y, p.z)
        self.z = at[2] + p.z      # enough: nothing checked here sits under a turned parent
        for child in transform.m_Children:
            node = Node(child.read().m_GameObject.read(), (0, 0, self.z))
            self.children.setdefault(node.name, node)
            self.children.setdefault((node.name, len(self.children)), node)

    def __getitem__(self, path):
        node = self
        for name in path.split('/'):
            assert name in node.children, f'missing {path} (at {name})'
            node = node.children[name]
        return node

    def walk(self):
        yield self
        for key, node in self.children.items():
            if not isinstance(key, tuple) or self.children[node.name] is not node:
                yield from node.walk()

    def get(self, kind):
        """Built-in components by type, scripts by class name; as raw data."""
        for name, part in self.parts:
            if name == kind:
                yield part.read()
            elif name == 'MonoBehaviour':
                script = part.deref().read(check_read=False).m_Script.read().m_ClassName
                if script == kind:
                    yield part.deref().read_typetree()

    def one(self, kind):
        found = list(self.get(kind))
        assert len(found) == 1, f'{self.name}: {len(found)} x {kind}'
        return found[0]


prefabs = {o.peek_name().lower(): o for o in env.objects if o.type.name == 'GameObject' and o.peek_name().startswith(ID)}
car = Node(prefabs[f'{ID}_template'.lower()].read())
ext = Node(next(o for name, o in prefabs.items() if 'interactables' in name and 'explod' not in name).read())
nodes, inside = list(car.walk()), list(ext.walk())
count = lambda where, kind: sum(len(list(n.get(kind))) for n in where)
near = lambda a, b, tol=.002: abs(a - b) < tol
checks = []


def check(name, ok, note=''):
    checks.append(ok)
    print(('ok    ' if ok else 'FAIL  ') + name + (f'  ({note})' if note != '' else ''))


# Water, service and hatch
water = car['[sim]/water'].one('ResourceContainerProxy')
check('water only, spawns full', count(nodes, 'ResourceContainerProxy') == 1 and
      water['capacity'] == water['defaultValue'] == spec['capacity'], f"{water['capacity']:.0f} L")
check('simulation is a tank, a hatch and a lamp switch', not [n.name for n in car['[sim]'].walk()
      if any(w in n.name.lower() for w in ('coal', 'dynamo', 'electronicsfuse'))])
livery = next(data for o in env.objects if o.type.name == 'MonoBehaviour'
              for data in [o.read_typetree()] if 'UnlockableAsWorkTrain' in data)
check('career work train', livery['id'] == ID and livery['UnlockableAsWorkTrain'] and not livery['LocoSpawnGroups'],
      f"{livery['UnlockPrice']:.0f} to buy, {livery['SummonPrice']:.0f} to summon")
# The game builds its simulation from this list and abandons the car on a repeat,
# leaving no walkable colliders, no hatch and no brakes: that was 0.3.0.
parts = {part.path_id: data for n in car['[sim]'].walk() for name, part in n.parts if name == 'MonoBehaviour'
         for data in [part.deref().read_typetree()] if 'ID' in data}
order = [entry['m_PathID'] for entry in car['[sim]'].one('SimConnectionsDefinitionProxy')['executionOrder']]
ids = [parts[i]['ID'] for i in order]
check('each simulation part listed exactly once', sorted(order) == sorted(parts) and len(set(ids)) == len(ids), ', '.join(ids))
ports = {value for n in nodes + inside for name, part in n.parts if name == 'MonoBehaviour'
         for key, value in part.deref().read_typetree().items()
         if key in ('portId', 'providerPortId', 'consumerPortId', 'headlightControlFrontId', 'headlightControlRearId', 'powerFuseId') and value}
check('every control reference has its part', ports and {p.split('.')[0] for p in ports} <= set(ids), f'{len(ports)} references')
links = [n.name for n in nodes for kind in ('BroadcastPortValueProviderProxy', 'BroadcastPortValueConsumerProxy') for _ in n.get(kind)]
check('only water is linked to the engine', links and set(links) == {'water'}, f'{len(links)} links')
check('one service collider, on the main box', count(nodes, 'ServiceCollider') == 1 and
      count([car['[colliders]/[collision]/Cube']], 'ServiceCollider') == 1)
receivers = [n for n in inside if list(n.get('LocoResourceReceiverProxy'))]
check('one filling point, for water', len(receivers) == 1 and
      receivers[0].one('LocoResourceReceiverProxy')['resourceType'] == 20 and
      receivers[0].one('BoxCollider').m_IsTrigger)
check('one working hatch', count(inside, 'LeverProxy') == 1 and
      ext['TenderShaft/C_TenderShaft'].one('InteractablePortFeederProxy')['portId'] == 'hatch.EXT_IN')
check('handbrake and brake release', '[brake s282]' in ext.children and '[brake release]' in ext.children)

# Colliders: Car Loader wants these three groups off in the prefab, the game turns them on nearby
def solid(node):
    mesh = node.one('MeshCollider').m_Mesh.read()
    return mesh.m_IsReadable and mesh.m_VertexData.m_VertexCount > 0
groups = car['[colliders]']
check('walkable and item colliders', all(solid(groups[f'[{kind}]/{part}']) for kind in ('walkable', 'items') for part in ('MeshCollider', 'aux_railings')))
check('collider groups start as the game expects', groups['[collision]'].active and
      not any(groups[f'[{kind}]'].active for kind in ('walkable', 'items', 'camera dampening')))
lid = next(ext['TenderShaft/C_TenderShaft/model'].get('MeshFilter')).m_Mesh.read().m_LocalAABB
shaft, door = ext['TenderShaft'].local, ext['TenderShaft/C_TenderShaft'].local
check('hatch lid closed over the filling point', near(shaft[1] + door[1], 3.044) and lid.m_Extent.x > .8 and
      abs(shaft[2] + door[2] + lid.m_Center.z - receivers[0].local[2]) < .05)
check('railings can be hidden', sum(n.name == 'aux_railings' for n in nodes) == 4)

# Couplers and beam
front, rear = car['[coupler_rig_front]'], car['[coupler_rig_rear]']
check('couplers', near(front.z + .249, spec['front']) and near(rear.z - .249, spec['rear']),
      f'front {front.z + .249:.3f}, rear {rear.z - .249:.3f}')
check('front holders empty, rear buffers fitted',
      all(not list(front['Buffer_F' + s].get('MeshFilter')) and list(rear['Buffer_R' + s].get('MeshFilter')) for s in 'LR'))
sides = [next(rear['Buffer_R' + s].get('MeshFilter')).m_Mesh.read().m_LocalAABB.m_Center.x for s in 'LR']
check('each rear buffer follows its own side', sides[0] > .5 and sides[1] < -.5)
anchors = [front['BuffersAndChainRig/buffer anchor ' + s].local for s in ('left', 'right')]
check('front anchors', near(anchors[0][0], -.864) and near(anchors[1][0], .864) and anchors[0][2] > .3, anchors[0][2])
main = car['[colliders]/[collision]/Cube'].one('BoxCollider')
check('tank block keeps the stock distance from the coupler', near(
    spec['front'] - (car['[colliders]/[collision]/Cube'].z + main.m_Center.z + main.m_Size.z / 2), .35, .005))

# Float gauge: stock slider and reader on the body itself
gauge = car['[water gauge]']
slider = gauge.one('IndicatorSliderProxy')
check('gauge reads the water level', gauge.one('IndicatorPortReaderProxy')['portId'] == 'water.NORMALIZED')
check('gauge travel', near(slider['endPosition']['y'] - slider['startPosition']['y'], spec['stroke']) and
      slider['pointer']['m_PathID'] != 0, f"{spec['stroke']} m")
rod = next(gauge['rod/gauge_LOD0'].get('MeshFilter')).m_Mesh.read().m_LocalAABB
check('empty rod stays inside the tender', rod.m_Center.y - rod.m_Extent.y > .75, f'{rod.m_Center.y - rod.m_Extent.y:.2f} m above rail')

# Body, pipes, lamp and the names Car Changer looks for
for path in ('LocoS282B_Body/LOD0/s282_tender', 'LocoS282B_Body/LOD0/s282_tender_cab',
             'LocoS282B_Headlights/RearSide/ext headlights_glass_R', 'LocoS282B_Headlights/RearSide/HeadlightRightHigh/Glare',
             'LocoS282B_Headlights/RearSide/HeadlightRightLow/Glare'):
    check(path, any(n for n in [car[path]] if list(n.get('MeshRenderer'))))
for path in ('Coal&Water/I_TenderCoal/coal1', 'Coal&Water/I_TenderWater/tender_water_scaler/tender_water', 'TenderShaft/C_TenderShaft/model'):
    check(path, bool(list(ext[path].get('MeshRenderer'))))
check('dummy coal hidden', not ext['Coal&Water/I_TenderCoal'].active)
check('pipes hidden until coupled', not car['[aux water pipes]'].active)
check('body has four LODs', len(car['LocoS282B_Body'].one('LODGroup').m_LODs) == 4)
lights = car['LocoS282B_Headlights'].one('HeadlightsMainControllerProxy')
check('lamp wiring', lights['headlightControlRearId'] == 'headlightsControlRear.EXT_IN' and lights['powerFuseId'] == 'fusebox.ELECTRONICS_MAIN')

check('lamp follows the car ahead', count(nodes, 'NoCableHeadlightsController') == 1)

# Every material must be one the game can supply
wanted = {r['ReplacementName'] for n in nodes + inside for g in n.get('MaterialGrabberRenderer') for r in g['Replacements']}
known = {'LocoS282B_Body', 'LocoS282A_Interior', 'LocoS282B_TenderWater', 'headlights', 'headlights_lit', 'HeadlightsGlare', 'SleeperNew'}
check('game materials', wanted <= known, ', '.join(sorted(wanted)))
# (Car Loader throws the placeholder bogies away and fits the game's own.)
placeholder = {id(n) for end in 'FR' for n in car['Bogie' + end].walk()}
bare = [n.name for n in nodes + inside if id(n) not in placeholder and not n.name.startswith('gauge_') and list(n.get('MeshRenderer')) and not list(n.get('MaterialGrabberRenderer'))]
check('every visible part has a game material', not bare, bare or '')

info = json.loads((FOLDER / 'Info.json').read_text())
if 'AssemblyName' in info:
    check('DLL beside the bundle', (FOLDER / info['AssemblyName']).exists() and info['Id'] == ID)
print(f'{sum(checks)}/{len(checks)} passed, bundle {(FOLDER / "ccl_bundle").stat().st_size / 1e6:.2f} MB')
sys.exit(not all(checks))
