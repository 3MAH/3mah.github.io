"""Blender (bpy) studio look shared by the 3MAH renders.

Emission-only materials driven by a satin-steel matcap read with the camera-space
normal, so the result does not depend on lights: steel where the field is low,
fading (0 -> 0.18) into a viridis ramp shaded by the same matcap; rigid tools in
a darker brushed steel. Meshes carry two point attributes, ``render_normal``
(world-space shading normal) and ``field`` (in [0, 1]).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

MATCAP = Path(__file__).resolve().parent / "assets" / "steel_matcap.png"
# Colour ramp (linear RGB) from 0 to 1 in 16 equal steps
RAMP = [
    (0.0638, 0.0234, 0.1929), (0.0572, 0.0443, 0.2297), (0.0474, 0.0715, 0.2527),
    (0.0377, 0.1039, 0.2645), (0.0303, 0.1379, 0.2697), (0.0240, 0.1789, 0.2718),
    (0.0191, 0.2251, 0.2707), (0.0151, 0.2773, 0.2646), (0.0133, 0.3317, 0.2519),
    (0.0168, 0.3961, 0.2287), (0.0320, 0.4650, 0.1953), (0.0679, 0.5357, 0.1537),
    (0.1295, 0.5996, 0.1114), (0.2387, 0.6622, 0.0675), (0.4038, 0.7143, 0.0320),
    (0.6288, 0.7549, 0.0117), (0.8808, 0.7870, 0.0121),
]


def vertex_normals(points: np.ndarray, quads: np.ndarray) -> np.ndarray:
    p = points[quads]
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    acc = np.zeros_like(points)
    for k in range(4):
        np.add.at(acc, quads[:, k], n)
    norm = np.linalg.norm(acc, axis=1, keepdims=True)
    return acc / np.where(norm > 0, norm, 1.0)


def _matcap(nodes, links, normal):
    import bpy

    transform = nodes.new("ShaderNodeVectorTransform")
    transform.vector_type, transform.convert_from, transform.convert_to = "NORMAL", "WORLD", "CAMERA"
    links.new(normal, transform.inputs["Vector"])
    uv = nodes.new("ShaderNodeVectorMath")
    uv.operation = "MULTIPLY_ADD"
    links.new(transform.outputs["Vector"], uv.inputs[0])
    uv.inputs[1].default_value = (0.5, 0.5, 0.0)
    uv.inputs[2].default_value = (0.5, 0.5, 0.0)
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(MATCAP), check_existing=True)
    tex.extension = "EXTEND"
    links.new(uv.outputs["Vector"], tex.inputs["Vector"])
    return tex.outputs["Color"]


def _emission(name: str, strength: float = 1.0):
    import bpy

    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = strength
    links.new(emission.outputs["Emission"], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return mat, nodes, links, emission


def satin_material():
    mat, nodes, links, emission = _emission("Satin steel and field")
    normal = nodes.new("ShaderNodeAttribute")
    normal.attribute_name = "render_normal"
    steel = _matcap(nodes, links, normal.outputs["Vector"])
    field = nodes.new("ShaderNodeAttribute")
    field.attribute_name = "field"
    ramp = nodes.new("ShaderNodeValToRGB")
    for _ in range(len(RAMP) - 2):
        ramp.color_ramp.elements.new(0.5)
    for k, (element, rgb) in enumerate(zip(ramp.color_ramp.elements, RAMP)):
        element.position = k / (len(RAMP) - 1)
        element.color = (*rgb, 1.0)
    links.new(field.outputs["Fac"], ramp.inputs["Fac"])
    shine = nodes.new("ShaderNodeMath")
    shine.operation = "MULTIPLY_ADD"
    links.new(steel, shine.inputs[0])
    shine.inputs[1].default_value, shine.inputs[2].default_value = 0.68, 0.55
    tint = nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    links.new(ramp.outputs["Color"], tint.inputs["A"])
    links.new(shine.outputs["Value"], tint.inputs["B"])
    fade = nodes.new("ShaderNodeMapRange")
    fade.inputs["From Max"].default_value = 0.18
    links.new(field.outputs["Fac"], fade.inputs["Value"])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    links.new(fade.outputs["Result"], mix.inputs["Factor"])
    links.new(steel, mix.inputs["A"])
    links.new(tint.outputs["Result"], mix.inputs["B"])
    links.new(mix.outputs["Result"], emission.inputs["Color"])
    return mat


def tool_material():
    mat, nodes, links, emission = _emission("Brushed tools", 0.58)
    links.new(_matcap(nodes, links, nodes.new("ShaderNodeNewGeometry").outputs["Normal"]),
              emission.inputs["Color"])
    return mat


def new_scene(resolution: tuple[int, int], samples: int):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.image_settings.color_mode = "RGBA"
    return scene


def ortho_camera(scene, eye, target, up, ortho_scale: float) -> None:
    import bpy
    from mathutils import Matrix, Vector

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = ortho_scale
    camera.location = Vector(eye)
    back = (Vector(eye) - Vector(target)).normalized()
    right = Vector(up).cross(back).normalized()
    camera.rotation_euler = Matrix((right, back.cross(right), back)).transposed().to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera


class FieldMesh:
    """A quad mesh whose points, shading normals and field are updated every frame."""

    def __init__(self, scene, name: str, points: np.ndarray, quads: np.ndarray):
        import bpy

        self.quads = quads
        self.mesh = bpy.data.meshes.new(name)
        self.mesh.from_pydata(points.tolist(), [], quads.tolist())
        self.normal = self.mesh.attributes.new("render_normal", "FLOAT_VECTOR", "POINT")
        self.field = self.mesh.attributes.new("field", "FLOAT", "POINT")
        self.mesh.materials.append(satin_material())
        scene.collection.objects.link(bpy.data.objects.new(name, self.mesh))

    def update(self, points: np.ndarray, field: np.ndarray, normals: np.ndarray | None = None) -> None:
        normals = vertex_normals(points, self.quads) if normals is None else normals
        self.mesh.vertices.foreach_set("co", points.ravel().astype(np.float32))
        self.normal.data.foreach_set("vector", normals.ravel().astype(np.float32))
        self.field.data.foreach_set("value", np.clip(field, 0.0, 1.0).astype(np.float32))
        self.mesh.update()


def render_still(scene, path: Path) -> None:
    import bpy

    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
