# Render scripts

Generate every PNG that lives under `docs/assets/images/index/{simcoon,fedoo,microgen}/`.
The scripts are not run by Zensical — they are run **once** locally, and their
output PNGs are committed alongside the rest of the site.

## Layout

| File | What it produces |
| --- | --- |
| `render_simcoon.py` | Mori-Tanaka homogenization, directional stiffness rose, SMA loop, yield surfaces. Pure matplotlib + simcoon. Quick (< 10 s). |
| `render_simcoon_identification.py` | Drives the new `EPCHA` Chaboche cyclic identification example merged into simcoon master — fits 7 parameters from 3 cyclic uniaxial tests via differential evolution and saves a brand-styled experiment-vs-fit plot to `simcoon_chaboche_identification.png`. Needs the simcoon source tree (defaults to `~/Documents/GitHub/simcoon`, override with `SIMCOON_REPO=…`); takes 1–2 min. |
| `render_simcoon_dfa_identification.py` | Animation of the blog post "A yield surface learns its shape": a DFA foam criterion identified with `simcoon.identify.identification` and drawn as a pyvista wireframe at each step. Writes `docs/assets/videos/simcoon_dfa_identification.{webp,png}` and a GIF for social networks in `results/` (not committed). Needs simcoon >= 2.7 and pyvista; a few seconds. |
| `render_fedoo.py` | All `docs/assets/images/index/fedoo/*.png` (plate with hole, Kelvin RVE periodic homog, IPC indentation, tube-compression triptych, beam lattice, shell pressure, hero square). Uses fedoo + simcoon (EPCHA / EPICP UMATs) + pyvista. |
| `render_libraries.py` | The images of the two "one script, three imports" examples (`docs/assets/images/libraries/`): the elasto-plastic gyroid of the home page (periodic mesh, equivalent plastic strain, macroscopic response with its tangent modulus) and the Kelvin cell of the Libraries page (periodic mesh, shear load case, directional Young's modulus). Two stages: `mesh` (microgen with the CAD backend + gmsh + the `mmg` executables) then `render` (fedoo + simcoon + pyvista); the gyroid solve takes a few minutes and is cached in `_render_inputs/`. |
| `render_microgen.py` | TPMS hero stack: cylinder, sphere, helix sweep, graded gyroid, surfaces grid, warm-cylinder variant. Pure pyvista, reads VTK meshes from `_render_inputs/`. |
| `render_microgen_hero.py` | Mesh-edge close-up of the graded gyroid (`microgen_hero.png`). |
| `render_banner_cylinder.py` | Splash banner image (`tpms_cylinder.png` — light-themed cylindrical gyroid with mesh visible). |
| `render_voronoi.py` | 3D Voronoi polycrystal tile (`voronoi_polycrystal.png`). Pure scipy + pyvista, no mesh input. |

## Blender renders (`renders/`)

Animated renders of fedoo simulations, driven directly with Blender (`bpy`, Cycles) in
the 3MAH studio look shared with the simulation handoff examples (`renders/_studio.py`).
Output: transparent looping WebP + PNG poster in `docs/assets/videos/`.

| File | What it produces |
| --- | --- |
| `renders/tube_compression.py` | `fedoo_tube_compression.webp` — axisymmetric tube crushing with IPC self-contact and simcoon EPICP plasticity, revolved over 270° (cut-away), coloured by the equivalent plastic strain. Home page showcase and fedoo page. Solve ≈ 30 s, render ≈ 1 s/frame. |
| `renders/_studio.py` | Shared Blender (`bpy`) studio look of the renders: satin-steel matcap (`renders/assets/steel_matcap.png`) fading into a viridis ramp where the field rises, brushed-steel tools, transparent background. |
| `renders/torsion.py` | `fedoo_torsion.webp` — finite-strain torsion of a neo-Hookean square bar (simcoon `NEOHC`), 1.25 turns through a `RigidTie` grip, twisted then released, coloured by von Mises. fedoo page. Solve ≈ 75 min (cached), render ≈ 1 s/frame. |

They are self-contained [uv scripts](https://docs.astral.sh/uv/guides/scripts/)
(Python 3.13, for the `bpy` wheel):

```bash
uv run scripts/renders/tube_compression.py                # Cycles, ≈ 1 s/frame
uv run scripts/renders/tube_compression.py --encode-only  # re-encode cached frames (--size, --quality, --fps)
```

The solve and the frames are cached in `renders/.cache/` (gitignored).

## Inputs

The microgen and fedoo renders need TPMS / lattice / Kelvin meshes — 15
files totalling ~440 MB. They are too large for git and are kept locally
(uncommitted, gitignored) at:

```
_render_inputs/
├── Kelvin.vtk             # truncated-octahedron RVE for periodic homog
├── cylinder_g5_tpms.vtk   # gyroid wrapped on a cylinder
├── gyroid_graded.vtk      # spatially graded gyroid
├── sphere_g4_tpms.vtk     # gyroid wrapped on a sphere
├── sweep_g7_helix.vtk     # gyroid swept along a helix
├── tanh_0.3_2_0.5.vtk     # graded gyroid for the mesh-edge close-up
└── surfaces_0.vtp … surfaces_8.vtp   # 9 unit-cell TPMS for the surfaces grid
```

The meshes were generated with
[microgen](https://3mah.github.io/microgen-docs/); the recipes are in
its example gallery.

## Running

Each script picks the right conda env from the comment block; in practice the
following works on macOS:

```bash
# the simcoon / matplotlib charts
conda activate 3mah && python scripts/render_simcoon.py
conda activate 3mah && python scripts/render_voronoi.py
conda activate 3mah && python scripts/render_microgen.py
conda activate 3mah && python scripts/render_microgen_hero.py
conda activate 3mah && python scripts/render_banner_cylinder.py

# fedoo simulations need its own env
conda activate fedoo && python scripts/render_fedoo.py
```

`render_fedoo.py:render_tube_compression` writes ~600 MB of intermediate
`.fdz` archives to a `tempfile.mkdtemp(prefix="fedoo_tube_")` directory and
unconditionally wipes them in a `finally` block. Stale `fedoo_tube_*` dirs
from earlier crashed runs are also swept on startup so the disk stays sane.

## After regenerating

1. `zensical build` to regenerate `site/`.
2. `git status` — only the changed PNGs and any source edits should appear;
   the `_render_inputs/`, `results/`, `examples/`, `site/` and `.fdz`
   directories are gitignored and will not show.
