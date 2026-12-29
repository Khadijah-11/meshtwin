"""Build the sea cage in Blender and export it as MeshTwin_Cage.glb.

Same size as the simulation: 1 unit = 1 m, 20 m wide, net 8 m deep, float at height 0.
Run it from Blender's Scripting tab, or: blender --background --python create_cage_blender.py
Then copy the .glb into dashboard/.
"""

import bpy, math, os

R, DEPTH = 10.0, 8.0
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()


def mat(name, rgba, metal=0.0, rough=0.6, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        m.blend_method = "BLEND"
    return m


hdpe = mat("HDPE_float", (0.05, 0.05, 0.06, 1), rough=0.4)
netm = mat("Net_nylon", (0.75, 0.78, 0.8, 1), rough=0.8)
steel = mat("Steel", (0.3, 0.3, 0.32, 1), metal=1.0, rough=0.35)
box = mat("ESP_box", (0.05, 0.45, 0.42, 1), rough=0.3)


def add(obj, m):
    obj.data.materials.append(m)
    return obj


# two HDPE float pipes + handrail (Blender is Z-up; glTF export converts to Y-up)
for z, minor, name in [
    (0.0, 0.35, "Float_inner"),
    (0.0, 0.35, "Float_outer"),
    (0.9, 0.12, "Handrail"),
]:
    major = R + (0.0 if name == "Float_inner" else 0.8 if name == "Float_outer" else 0.4)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=96,
        minor_segments=12,
        location=(0, 0, z),
    )
    add(bpy.context.object, hdpe).name = name
# stanchions
for i in range(24):
    a = 2 * math.pi * i / 24
    rr = R + 0.4
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.06, depth=0.9, location=(rr * math.cos(a), rr * math.sin(a), 0.45)
    )
    add(bpy.context.object, hdpe).name = f"Stanchion_{i}"
# net wall: open cylinder turned into a mesh of twines with a Wireframe modifier
bpy.ops.mesh.primitive_cylinder_add(
    vertices=72, radius=R, depth=DEPTH, location=(0, 0, -DEPTH / 2), end_fill_type="NOTHING"
)
net = bpy.context.object
net.name = "Net_wall"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.subdivide(number_cuts=11)
bpy.ops.object.mode_set(mode="OBJECT")
w = net.modifiers.new("twine", "WIREFRAME")
w.thickness = 0.03
add(net, netm)
# net bottom
bpy.ops.mesh.primitive_circle_add(
    vertices=72, radius=R, fill_type="TRIFAN", location=(0, 0, -DEPTH)
)
bot = bpy.context.object
bot.name = "Net_bottom"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.subdivide(number_cuts=3)
bpy.ops.object.mode_set(mode="OBJECT")
bot.modifiers.new("twine", "WIREFRAME").thickness = 0.03
add(bot, netm)
# sinker tube
bpy.ops.mesh.primitive_torus_add(
    major_radius=R, minor_radius=0.15, major_segments=96, minor_segments=8, location=(0, 0, -DEPTH)
)
add(bpy.context.object, steel).name = "Sinker_tube"
# ESP32 waterproof box on the float, at the same spot as in the web scene (x=-10.3)
bpy.ops.mesh.primitive_cube_add(size=1, location=(-10.3, 0, 1.3))
b = bpy.context.object
b.scale = (1.4, 1.0, 0.8)
add(b, box).name = "ESP32_box"

bpy.ops.object.select_all(action="SELECT")
for o in bpy.context.selected_objects:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
here = (
    os.path.dirname(bpy.data.filepath)
    if bpy.data.filepath
    else os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
)
out = os.path.join(here, "MeshTwin_Cage.glb")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True)
print("exported", out)
