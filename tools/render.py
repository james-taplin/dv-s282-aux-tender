"""Blender preview: blender -b -P render.py -- scene.json

scene.json: {"parts": [{"file", "materials": [...]}], "textures": {name: png},
             "views": [{"out", "eye", "at", "lens" or "ortho", "clip"}], "size": [w, h]}
Files are the .npz meshes used by the other tools, in Unity car space.
"""
import json
import sys

import bpy
import numpy as np
from mathutils import Vector

scene = json.load(open(sys.argv[sys.argv.index('--') + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene


def swap(a):  # Unity (left handed, Y up) to Blender (right handed, Z up)
    return np.asarray(a, float)[..., [0, 2, 1]]


mats = {}


def material(name):
    if name in mats:
        return mats[name]
    m = mats[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, bsdf = m.node_tree, m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = .85
    m.use_backface_culling = not scene.get('double_sided')
    file = scene['textures'].get(name)
    if isinstance(file, str):
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(file)
        gain = nt.nodes.new('ShaderNodeBrightContrast')
        gain.inputs['Bright'].default_value = scene.get('bright', .03)
        nt.links.new(tex.outputs['Color'], gain.inputs['Color'])
        nt.links.new(gain.outputs['Color'], bsdf.inputs['Base Color'])
    elif file:
        bsdf.inputs['Base Color'].default_value = (*file, 1)
    return m


for part in scene['parts']:
    d = np.load(part['file'])
    tris = [d[k] for k in sorted((k for k in d.files if k[0] == 't'), key=lambda k: int(k[1:]))]
    faces = np.concatenate(tris)[:, ::-1]  # Unity fronts are clockwise
    me = bpy.data.meshes.new(part['file'])
    me.from_pydata(swap(d['p']).tolist(), [], faces.tolist())
    uv = me.uv_layers.new()
    uv.data.foreach_set('uv', d['uv'][faces.reshape(-1)].astype('f').ravel())
    names = part['materials']
    for n in names:
        me.materials.append(material(n))
    me.polygons.foreach_set('material_index', np.repeat(np.arange(len(tris)), [len(t) for t in tris]) % max(len(names), 1))
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.normals_split_custom_set_from_vertices(swap(d['n']).tolist())
    S.collection.objects.link(bpy.data.objects.new(me.name, me))

world = S.world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.75, .8, .86, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = scene.get('ambient', .7)
for direction, power in ((( -.5, -.7, -1), 3.2), ((.8, .5, -.35), 1.4)):
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = power
    sun.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
    S.collection.objects.link(sun)
S.render.engine = next(e for e in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE')
                       if e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys()) \
    if 'engine' in bpy.types.RenderSettings.bl_rna.properties else 'BLENDER_EEVEE'
S.eevee.taa_render_samples = 16
S.view_settings.view_transform = 'Standard'
S.render.resolution_x, S.render.resolution_y = scene.get('size', [1400, 900])
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
S.collection.objects.link(cam)
S.camera = cam
for v in scene['views']:
    eye, at = Vector(swap(v['eye'])), Vector(swap(v['at']))
    cam.location = eye
    cam.rotation_euler = (at - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO' if 'ortho' in v else 'PERSP'
    if 'ortho' in v:
        cam.data.ortho_scale = v['ortho']
    cam.data.lens = v.get('lens', 35)
    cam.data.clip_start, cam.data.clip_end = v.get('clip', [.05, 200])
    S.render.filepath = v['out']
    bpy.ops.render.render(write_still=True)
