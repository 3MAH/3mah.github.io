"""Axial crushing of an elasto-plastic tube with IPC self-contact (fedoo).

Adapted from fedoo's ``examples/contact/ipc_tube_compression.py``: the
axisymmetric (2Daxi) section is solved with fedoo + simcoon (EPICP
plasticity) and ``IPCSelfContact``, then revolved over 270 degrees to show a
cut-away of the folds, coloured by the equivalent plastic strain, and
rendered directly with Blender (bpy) in the 3MAH studio style (``_studio.py``).

    uv run scripts/renders/tube_compression.py                # Blender (Cycles)
    uv run scripts/renders/tube_compression.py --encode-only  # re-encode cached frames
"""

# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = [
#   "fedoo[plot]>=1.2",
#   "simcoon",
#   "ipctk",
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
from _common import CACHE_DIR, OUT_DIR, encode_webp, interpolate_states  # noqa: E402
from _studio import FieldMesh, new_scene, ortho_camera, render_still, tool_material, vertex_normals  # noqa: E402

warnings.filterwarnings("ignore", message=".*fast direct sparse solver.*")

BAND = "#18252d"  # background of the fedoo page band, baked into the frames
TOP = 540  # frames cut above this row: the tall tube is seen whole once it is crushed
CACHE = CACHE_DIR / "tube_compression.npz"
REVOLVE_DEG = 270.0
SEGMENTS = 144
RESOLUTION = (1280, 1280)
NX, NY = 5, 240  # section nodes across the wall and along the axis


def solve() -> dict[str, np.ndarray]:
    if CACHE.exists():
        return dict(np.load(CACHE))
    import fedoo as fd

    fd.ModelingSpace("2Daxi")
    mesh = fd.mesh.rectangle_mesh(5, 240, 23, 25, 0, 180)
    props = np.array([200e3, 0.3, 1e-5, 300, 1000, 0.3])
    material = fd.constitutivelaw.Simcoon("EPICP", props)
    wf = fd.weakform.StressEquilibrium(material, nlgeom="UL")
    solid = fd.Assembly.create(wf, mesh)
    contact = fd.constraint.IPCSelfContact(mesh, dhat=1e-3, dhat_is_relative=True)
    pb = fd.problem.NonLinear(fd.Assembly.sum(solid, contact), nlgeom="UL")
    pb.set_nr_criterion("Displacement", tol=1e-2, max_subiter=20, adaptive_stiffness=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    res = pb.add_output(str(CACHE_DIR / "tube_compression"), solid, ["Disp", "P"])
    pb.bc.add("Dirichlet", mesh.node_sets["bottom"], "Disp", 0)
    pb.bc.add("Dirichlet", mesh.node_sets["top"], "Disp", [0, -150])
    pb.add_line_search()
    pb.nlsolve(dt=0.01, tmax=1, update_dt=True, print_info=1, dt_min=1e-8)

    times, disps, ps = [0.0], [np.zeros_like(mesh.nodes)], [np.zeros(mesh.n_nodes)]
    for i in range(len(res.list_data)):
        res.load(i)
        times.append(float(res.scalar_data["Time"]))
        disps.append(np.asarray(res.node_data["Disp"]).T.copy())
        ps.append(np.asarray(res.get_data("P", data_type="Node")).ravel().copy())
    data = {
        "nodes": mesh.nodes,
        "elements": mesh.elements,
        "times": np.array(times),
        "disp": np.array(disps),
        "p": np.array(ps),
    }
    np.savez_compressed(CACHE, **data)
    return data


def revolve(rz: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """(r, z) points revolved about the vertical axis at the angles theta -> (n, len(theta), 3)."""
    r, z = rz[:, 0, None], rz[:, 1, None]
    return np.stack([r * np.cos(theta), np.broadcast_to(z, (len(rz), len(theta))), -r * np.sin(theta)], -1)


class Tube:
    """Cut-away tube: the four sides of the section revolved (each with its own vertices,
    so that the section corners stay sharp) and the two flat cut faces."""

    def __init__(self, elements: np.ndarray):
        grid = np.arange(NX * NY).reshape(NY, NX)
        self.sides = [grid[:, 0], grid[:, -1], grid[0, :], grid[-1, :]]  # inner, outer, bottom, top
        self.theta = np.radians(np.linspace(0.0, REVOLVE_DEG, SEGMENTS + 1))
        quads, offset = [], 0
        for side in self.sides:
            m, s = len(side), SEGMENTS + 1
            idx = np.arange(m * s).reshape(m, s) + offset
            quads.append(np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4))
            offset += m * s
        self.n_shell = offset
        quads.append(elements + offset)
        quads.append(elements[:, ::-1] + offset + NX * NY)
        self.quads = np.concatenate(quads)
        self.flip = None

    def points(self, rz: np.ndarray) -> np.ndarray:
        shell = [revolve(rz[side], self.theta).reshape(-1, 3) for side in self.sides]
        cuts = [revolve(rz, self.theta[[0]]).reshape(-1, 3), revolve(rz, self.theta[[-1]]).reshape(-1, 3)]
        return np.concatenate(shell + cuts)

    def normals(self, points: np.ndarray) -> np.ndarray:
        n = vertex_normals(points, self.quads)
        if self.flip is None:  # orient each side outwards, once, on the undeformed tube
            expected = [(-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0)]
            self.flip, start = np.ones(len(points)), 0
            for side, e in zip(self.sides, expected):
                count = len(side) * (SEGMENTS + 1)
                block = slice(start, start + count)
                radial = points[block] * np.array([1.0, 0.0, 1.0])
                radial /= np.linalg.norm(radial, axis=1, keepdims=True)
                direction = radial * e[0] + np.array([0.0, e[1], 0.0])
                self.flip[block] = np.sign(np.sum(n[block] * direction, axis=1).mean())
                start += count
        n = n * self.flip[:, None]
        cut = NX * NY
        end = np.radians(REVOLVE_DEG)
        n[self.n_shell:self.n_shell + cut] = (0.0, 0.0, 1.0)  # facing back, against the sweep
        n[self.n_shell + cut:] = (-np.sin(end), 0.0, -np.cos(end))
        return n

    def field(self, values: np.ndarray) -> np.ndarray:
        shell = [np.repeat(values[side], SEGMENTS + 1) for side in self.sides]
        return np.concatenate(shell + [values, values])


def platen(scene, material):
    import bpy

    bpy.ops.mesh.primitive_cylinder_add(vertices=160, radius=34.0, depth=4.0, rotation=(np.pi / 2, 0, 0))
    obj = bpy.context.object
    obj.data.materials.append(material)
    bpy.ops.object.shade_smooth_by_angle(angle=np.radians(40.0))
    return obj


def render(d: dict[str, np.ndarray], samples: int, phases: np.ndarray, paths: list[Path]) -> None:
    times = d["times"] / d["times"][-1]
    disp, p = list(d["disp"]), list(d["p"])
    pmax = float(np.percentile(d["p"][-1], 99))
    h0 = float(d["nodes"][:, 1].max())
    top_nodes = d["nodes"][:, 1] == h0

    scene = new_scene(RESOLUTION, samples)
    tube = Tube(d["elements"])
    rest = tube.points(d["nodes"])
    bar = FieldMesh(scene, "tube", rest, tube.quads)
    tools = tool_material()
    bottom, top = platen(scene, tools), platen(scene, tools)
    bottom.location = (0.0, -2.0, 0.0)
    ortho_camera(scene, (170.0, 190.0, 230.0), (0.0, 88.0, 0.0), (0.0, 1.0, 0.0), 216.0)

    for k, (phase, path) in enumerate(zip(phases, paths)):
        u = interpolate_states(times, disp, phase)
        rz = d["nodes"] + u
        points = tube.points(rz)
        bar.update(points, tube.field(interpolate_states(times, p, phase) / pmax), tube.normals(points))
        top.location = (0.0, h0 + float(u[top_nodes, 1].mean()) + 2.0, 0.0)
        render_still(scene, path)
        print(f"\rframe {k + 1}/{len(paths)}", end="", flush=True)
    print()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=96)
    ap.add_argument("--hold", type=int, default=24, help="frames held on the crushed tube")
    ap.add_argument("--fps", type=int, default=20)  # 120 frames: 6 s loop, in step with the torsion
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--size", type=int, default=960, help="longest side of the WebP (px)")
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--encode-only", action="store_true", help="re-encode cached frames")
    ap.add_argument("--output", type=Path, default=OUT_DIR / "fedoo_tube_compression.webp")
    args = ap.parse_args()

    phases = np.r_[np.linspace(0, 1, args.frames), np.ones(args.hold)]
    frame_dir = CACHE_DIR / "frames" / args.output.stem
    frame_dir.mkdir(parents=True, exist_ok=True)
    paths = [frame_dir / f"frame_{k:04d}.png" for k in range(len(phases))]
    if not args.encode_only:
        render(solve(), args.samples, phases, paths)
    encode_webp(paths, args.output, args.fps, args.size, args.quality, -1, background=BAND, top=TOP, fade=0.3)


if __name__ == "__main__":
    main()
