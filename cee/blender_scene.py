"""Private Blender-Python worker for a fixed CEE synthetic render."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EXPECTED={"Pedestal":(2.0,1.0,0.35),"Marker":(0.6,0.6,0.65)}
WIDTH, HEIGHT = 160,120

def aim(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()

def verify_dimensions(objects):
    for name, target in EXPECTED.items():
        obj=objects.get(name)
        if obj is None or obj.type!="MESH" or not all(math.isclose(a,b,rel_tol=0,abs_tol=1e-5) for a,b in zip(obj.dimensions,target)):
            raise ValueError("geometry_mismatch")
    return {k:[round(n,5) for n in objects[k].dimensions] for k in EXPECTED}

def mat(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    return m

def box(name, dims, xyz, color):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz)
    ob=bpy.context.object
    ob.name=name
    ob.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(mat(name,color))
    return ob

def build(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=8
    scene.cycles.seed=7
    scene.cycles.use_denoising=False
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    scene.render.resolution_x=WIDTH
    scene.render.resolution_y=HEIGHT
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.world=bpy.data.worlds.new("Neutral Studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.35,.35,.35,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value=.5
    p=box("Pedestal",EXPECTED["Pedestal"],(0,0,.175),(.08,.25,.65))
    m=box("Marker",EXPECTED["Marker"],(.25,0,.675),(.72,.33,.06))
    box("Floor",(200,200,.02),(0,0,-.02),(.45,.45,.45))
    bpy.ops.object.camera_add(location=(3.2,-4.6,2.8))
    cam=bpy.context.object;aim(cam,(0,0,.40));cam.data.type="ORTHO";cam.data.ortho_scale=3.7;scene.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(1,-3,4))
    light=bpy.context.object;aim(light,(0,0,0));light.data.energy=450;light.data.shape="DISK";light.data.size=3
    scene.render.filepath=str(out/"preview.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"))
    bpy.ops.render.render(write_still=True)
    bpy.ops.object.select_all(action="DESELECT")
    p.select_set(True);m.select_set(True)
    if "FINISHED" not in bpy.ops.export_scene.gltf(filepath=str(out/"scene.glb"),export_format="GLB",use_selection=True):
        raise RuntimeError("export_failed")

def verify(out):
    bpy.ops.wm.open_mainfile(filepath=str(out/"scene.blend"),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    if (s.render.engine,s.cycles.device,s.cycles.samples,s.render.threads)!=("CYCLES","CPU",8,2):
        raise ValueError("render_settings_changed")
    native=verify_dimensions(bpy.data.objects)
    img=bpy.data.images.load(str(out/"preview.png"),check_existing=False)
    samples=img.pixels[:]
    lumas=[sum(samples[i:i+3])/3 for i in range(0,len(samples),4)]
    span=max(lumas)-min(lumas)
    if list(img.size)!=[WIDTH,HEIGHT] or span<.10:
        raise ValueError("blank_or_wrong_size_render")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(out/"scene.glb")):
        raise ValueError("gltf_import_failed")
    exported=verify_dimensions(bpy.data.objects)
    (out/"blender-readback.json").write_text(json.dumps({"native_mesh_dimensions":native,
        "gltf_mesh_dimensions":exported,"render_luminance_range":round(span,4),
        "engine":"Cycles","device":"CPU","samples":8,"threads":2},indent=2)+"\n")

if __name__=="__main__":
    mode,dest=sys.argv[sys.argv.index("--")+1:]
    {"build":build,"verify":verify}[mode](Path(dest).resolve())
