"""Finite-strain torsion of a neo-Hookean bar, more than one full turn (fedoo + simcoon).

A square bar (2 x 2 x 8) is clamped on the left; its right end is held by a rigid
grip (``fd.constraint.RigidTie``) that is turned by 1.25 turns about the bar axis,
with the grip free to move axially, so the bar lengthens as it twists (Poynting
effect). Compressible neo-Hookean law from simcoon (``NEOHC``), updated
Lagrangian finite strain. The twist is played forward and back, coloured by the
von Mises stress, and rendered directly with Blender (bpy) in the style of the
3MAH studio renders: a satin-steel matcap that turns into a viridis colour ramp
where the field rises, on a transparent background.

    uv run scripts/renders/torsion.py                # Blender (Cycles)
    uv run scripts/renders/torsion.py --encode-only  # re-encode cached frames
"""

# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = [
#   "fedoo==1.3.0",
#   "simcoon==2.7.1",
#   "numpy>=2",
#   "pillow>=11",
#   "pyvista>=0.48",
#   "bpy==5.3.0",
# ]
# ///

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CACHE_DIR, OUT_DIR, encode_webp, interpolate_states, smoothstep  # noqa: E402
from _studio import satin_material, tool_material, vertex_normals  # noqa: E402

warnings.filterwarnings("ignore", message=".*fast direct sparse solver.*")

BAND = "#18252d"  # background of the fedoo page band, baked into the frames
CACHE = CACHE_DIR / "torsion_neohookean.npz"
L = 8.0
TURNS = 1.25
MU, KAPPA = 1.0, 10.0  # MPa: shear and bulk moduli (nu ~ 0.45)
RESOLUTION = (1600, 900)


def solve() -> dict[str, np.ndarray]:
    if CACHE.exists():
        return dict(np.load(CACHE))
    import fedoo as fd

    fd.ModelingSpace("3D")
    mesh = fd.mesh.box_mesh(nx=49, ny=13, nz=13, x_min=0, x_max=L, y_min=-1, y_max=1,
                            z_min=-1, z_max=1, elm_type="hex8")
    law = fd.constitutivelaw.Simcoon("NEOHC", np.array([MU, KAPPA]))
    wf = fd.weakform.StressEquilibrium(law, nlgeom="UL")
    wf.incompressibility = "auto"
    assembly = fd.Assembly.create(wf, mesh)
    pb = fd.problem.NonLinear(assembly, nlgeom="UL")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    res = pb.add_output(str(CACHE_DIR / "torsion_neohookean"), assembly, ["Disp", "Stress"])

    left = mesh.find_nodes("X", mesh.bounding_box.xmin)
    right = mesh.find_nodes("X", mesh.bounding_box.xmax)
    pb.bc.add(fd.constraint.RigidTie(right))
    pb.bc.add("Dirichlet", left, "Disp", 0.0)
    for dof in ("RigidDispY", "RigidDispZ", "RigidRotY", "RigidRotZ"):
        pb.bc.add("Dirichlet", dof, 0.0)
    pb.bc.add("Dirichlet", "RigidRotX", 2 * np.pi * TURNS)
    pb.nlsolve(dt=0.005, dt_max=0.01, tmax=1.0, update_dt=True, print_info=1,
               interval_output=0.01)

    times, disps, vms = [0.0], [np.zeros_like(mesh.nodes)], [np.zeros(mesh.n_nodes)]
    for i in range(len(res.list_data)):
        res.load(i)
        times.append(float(res.scalar_data["Time"]))
        disps.append(np.asarray(res.node_data["Disp"]).T.copy())
        vms.append(np.asarray(res.get_data("Stress", "vm", "Node")).ravel().copy())
    data = {
        "nodes": mesh.nodes,
        "times": np.array(times),
        "disp": np.array(disps),
        "vm": np.array(vms),
        "right": right,
    }
    np.savez_compressed(CACHE, **data)
    return data


def box_sides(nodes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Surface of the box mesh, one vertex set per side so that its edges stay sharp."""
    lo, hi = nodes.min(0), nodes.max(0)
    ids: list[np.ndarray] = []
    faces = []
    for axis in range(3):
        for value, sign in ((lo[axis], -1.0), (hi[axis], 1.0)):
            on = np.flatnonzero(np.isclose(nodes[:, axis], value))
            a, b = (k for k in range(3) if k != axis)
            ka, kb = nodes[on, a].round(9), nodes[on, b].round(9)
            ua, ub = np.unique(ka), np.unique(kb)
            offset = sum(len(i) for i in ids)
            grid = np.empty((len(ua), len(ub)), int)
            grid[np.searchsorted(ua, ka), np.searchsorted(ub, kb)] = np.arange(len(on)) + offset
            quads = np.stack(
                [grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]], -1
            ).reshape(-1, 4)
            p = nodes[on][quads[0] - offset]
            if np.cross(p[1] - p[0], p[3] - p[0])[axis] * sign < 0:
                quads = quads[:, ::-1]
            ids.append(on)
            faces.append(quads)
    return np.concatenate(ids), np.concatenate(faces)


def plate(scene, name: str, xs: tuple[float, float], half: float, material):
    import bpy

    mesh = bpy.data.meshes.new(name)
    corners = [[x, y, z] for x in xs for y in (-half, half) for z in (-half, half)]
    mesh.from_pydata(corners, [], [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1],
                                   [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def render(d: dict[str, np.ndarray], samples: int, paths: list[Path]) -> None:
    import bpy
    from mathutils import Matrix, Vector

    times = d["times"] / d["times"][-1]
    disp, vm = list(d["disp"]), list(d["vm"])
    vmax = float(np.percentile(d["vm"][-1], 99))
    ids, quads = box_sides(d["nodes"])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.image_settings.color_mode = "RGBA"

    mesh = bpy.data.meshes.new("bar")
    mesh.from_pydata(d["nodes"][ids].tolist(), [], quads.tolist())
    normal_attr = mesh.attributes.new("render_normal", "FLOAT_VECTOR", "POINT")
    field_attr = mesh.attributes.new("field", "FLOAT", "POINT")
    mesh.materials.append(satin_material())
    scene.collection.objects.link(bpy.data.objects.new("bar", mesh))

    tools = tool_material()
    plate(scene, "wall", (-0.5, 0.0), 1.7, tools)
    grip = plate(scene, "grip", (0.0, 0.4), 1.25, tools)
    grip_nodes = d["right"]

    target = Vector((L / 2, 0.0, 0.0))
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 12.5
    camera.location = target + Vector((5.5, 5.0, 8.5)) * 1.5
    back = (camera.location - target).normalized()
    right = Vector((0.0, 1.0, 0.0)).cross(back).normalized()
    camera.rotation_euler = Matrix((right, back.cross(right), back)).transposed().to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera

    phases = np.linspace(0, 1, len(paths), endpoint=False)
    for k, (phase, path) in enumerate(zip(phases, paths)):
        t = smoothstep(0.5 - 0.5 * np.cos(2 * np.pi * phase))  # twist, then release
        u = interpolate_states(times, disp, t)
        points = (d["nodes"] + u)[ids]
        grip.location = (L + float(u[grip_nodes, 0].mean()), 0.0, 0.0)
        grip.rotation_euler = (2 * np.pi * TURNS * t, 0.0, 0.0)
        mesh.vertices.foreach_set("co", points.ravel().astype(np.float32))
        normal_attr.data.foreach_set("vector", vertex_normals(points, quads).ravel().astype(np.float32))
        field = np.clip(interpolate_states(times, vm, t)[ids] / vmax, 0.0, 1.0)
        field_attr.data.foreach_set("value", field.astype(np.float32))
        mesh.update()
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print(f"\rframe {k + 1}/{len(paths)}", end="", flush=True)
    print()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=120)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--size", type=int, default=960, help="longest side of the WebP (px)")
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--encode-only", action="store_true", help="re-encode cached frames")
    ap.add_argument("--output", type=Path, default=OUT_DIR / "fedoo_torsion.webp")
    args = ap.parse_args()

    frame_dir = CACHE_DIR / "frames" / args.output.stem
    frame_dir.mkdir(parents=True, exist_ok=True)
    paths = [frame_dir / f"frame_{k:04d}.png" for k in range(args.frames)]
    if not args.encode_only:
        render(solve(), args.samples, paths)
    hold = [paths[-1]] * 24  # rest pause: 6 s loop at 24 fps, in step with the tube
    encode_webp(paths + hold, args.output, args.fps, args.size, args.quality, args.frames // 2, background=BAND)


if __name__ == "__main__":
    main()
