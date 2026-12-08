"""A yield surface learns its shape: inverse identification of a foam criterion, as a wireframe.

The Deshpande-Fleck-Ashby (DFA) criterion of a foam depends on the pressure, so its yield
surface is closed in the space of the principal stresses. ``simcoon.identify.identification``
fits its parameters F, G, H and K on noisy yield points, and the surface is redrawn at each
improvement of the optimizer.

Output:
    docs/assets/videos/simcoon_dfa_identification.webp   (the blog post)
    docs/assets/videos/simcoon_dfa_identification.png    (its poster, the last frame)
    results/simcoon_dfa_identification.gif               (social networks, not committed)

Needs simcoon (>= 2.7), pyvista and pillow; runs in a few seconds.
"""

from pathlib import Path

import numpy as np
import pyvista as pv
import vtk
from PIL import Image, ImageDraw, ImageFont

import simcoon as sim
from simcoon.identify import identification
from simcoon.parameter import Parameter

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "assets" / "videos" / "simcoon_dfa_identification"
OUT_GIF = REPO / "results" / "simcoon_dfa_identification.gif"

RED, NAVY = "#a61b29", "#24445c"
SIGMA_Y = 300.0   # yield stress (MPa)
rng = np.random.default_rng(7)


# ----------------------------------------------------------------------------------------
# 1. The model: the DFA yield surface, as a distance to the origin along each direction
# ----------------------------------------------------------------------------------------
def radius(directions, p):
    """Norm of the principal stresses (s1, s2, s3) at yield along unit directions."""
    props = np.array([p[0], p[1], p[2], 1.5, 1.5, 1.5, p[3]])   # F, G, H, L, M, N, K
    eq = np.array([sim.DFA_stress(np.array([*d, 0.0, 0.0, 0.0]), props) for d in directions])
    with np.errstate(divide="ignore"):
        return np.where(eq > 1e-12, SIGMA_Y / eq, np.inf)   # K = 0 (Hill, Mises): open along the hydrostatic axis


# ----------------------------------------------------------------------------------------
# 2. The "experiments": 70 yield points of an anisotropic foam, measured with 3 % of noise
# ----------------------------------------------------------------------------------------
p_true = np.array([0.20, 1.00, 0.45, 0.55])
d_tests = rng.normal(size=(70, 3))
d_tests /= np.linalg.norm(d_tests, axis=1)[:, None]
r_tests = radius(d_tests, p_true) * (1.0 + 0.03 * rng.normal(size=len(d_tests)))


# ----------------------------------------------------------------------------------------
# 3. The identification: F, G, H, K from the experiments, starting from an isotropic foam
# ----------------------------------------------------------------------------------------
def misfit(p):
    """Root mean square relative distance of the experiments to the surface."""
    return np.sqrt(np.mean((r_tests / radius(d_tests, p) - 1.0) ** 2))


p_guess = np.array([0.5, 0.5, 0.5, 0.0])   # von Mises: F = G = H = 1/2, no pressure sensitivity
parameters = [Parameter(i, bounds=b) for i, b in enumerate([(0.05, 2.0)] * 3 + [(0.0, 4.0)])]
history = [p_guess]
identification(misfit, parameters, x0=p_guess, seed=3, popsize=6, maxiter=45, tol=0.0, polish=False,
               callback=lambda xk, convergence=0.0: history.append(np.array(xk)))
steps = [history[0]] + [p for p, previous in zip(history[1:], history) if not np.allclose(p, previous)]
print("identified:", np.round(steps[-1], 3), " target:", p_true,
      " misfit: %.3f -> %.3f" % (misfit(steps[0]), misfit(steps[-1])))

# ----------------------------------------------------------------------------------------
# 4. The animation: a triangle wireframe with hidden lines, the experiments as small spheres
# ----------------------------------------------------------------------------------------
H_CLIP = 1800.0   # the open Mises cylinder is cut by two planes normal to the hydrostatic axis, out of the frame
SERIF = "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"
SERIF_UP = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
GREY = "#9aa5b1"
MONO = "/System/Library/Fonts/Supplemental/Courier New.ttf"
sphere = pv.Icosphere(nsub=4, radius=1.0)
directions = np.array(sphere.points)
directions /= np.linalg.norm(directions, axis=1)[:, None]
experiments = pv.PolyData(d_tests * r_tests[:, None]).glyph(geom=pv.Sphere(radius=11.0), scale=False, orient=False)
hydro = np.ones(3) / np.sqrt(3.0)

# principal stress axes from the origin, with arrow heads, and the dashed hydrostatic axis
AXIS = 600.0
TIPS = {"1": (AXIS, 0, 0), "2": (0, AXIS, 0), "3": (0, 0, AXIS)}
axes = pv.merge([pv.Line((0, 0, 0), tip) for tip in TIPS.values()])
cones = pv.merge([pv.Cone(center=np.array(tip) * 1.04, direction=tip, height=44.0, radius=11.0, resolution=32)
                  for tip in TIPS.values()])
dashes = pv.merge([pv.Line(hydro * a, hydro * (a + 30.0)) for a in np.arange(-1000.0, 1000.0, 55.0)])

plotter = pv.Plotter(off_screen=True, window_size=(800, 800))
plotter.set_background("white")
plotter.add_mesh(axes, color=GREY, line_width=1.6, lighting=False)
plotter.add_mesh(cones, color=GREY, lighting=False)
plotter.add_mesh(dashes, color=GREY, line_width=1.2, lighting=False)
plotter.add_mesh(experiments, color=NAVY, lighting=False)
plotter.enable_parallel_projection()
plotter.camera.parallel_scale = 900.0


def yield_surface(p):
    """Wireframe of the yield surface; an open one (K = 0) is cut by two planes."""
    surface = pv.PolyData(directions * np.minimum(radius(directions, p), 4000.0)[:, None], sphere.faces)
    for side in (1.0, -1.0):
        surface = surface.clip(normal=side * hydro, origin=side * H_CLIP * hydro, invert=True)
    return surface.extract_surface(algorithm="dataset_surface")


def screen(point):
    coordinate = vtk.vtkCoordinate()
    coordinate.SetCoordinateSystemToWorld()
    coordinate.SetValue(*point)
    x, y = coordinate.GetComputedDisplayValue(plotter.renderer)
    return x, 800 - y


def sigma(draw, x, y, index, size=24, fill=NAVY):
    """sigma with a subscript, centred on (x, y)"""
    italic, upright = ImageFont.truetype(SERIF, size), ImageFont.truetype(SERIF_UP, int(size * 0.62))
    w = draw.textlength("σ", font=italic)
    draw.text((x - w / 2 - 4, y), "σ", font=italic, fill=fill, anchor="lm")
    draw.text((x + w / 2 - 3, y + size * 0.22), index, font=upright, fill=fill, anchor="lm")
    return x + w / 2 - 3 + draw.textlength(index, font=upright)


def hidden(surface, point):
    """True if the surface lies between the point and the (orthographic) camera."""
    towards_camera = np.array(plotter.camera.position) - np.array(plotter.camera.focal_point)
    towards_camera /= np.linalg.norm(towards_camera)
    hits, _ = surface.ray_trace(point + 5.0 * towards_camera, point + 5000.0 * towards_camera)
    return len(hits) > 0


def clear(image, box, margin=6):
    """True if no red wireframe pixel lies in the box (x0, y0, x1, y1) of the rendered frame."""
    x0, y0, x1, y1 = (int(round(v)) for v in (box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin))
    pixels = np.asarray(image)[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0), :3].astype(int)
    red = (pixels[..., 0] > 120) & (pixels[..., 0] - pixels[..., 1] > 50)
    return pixels.size > 0 and not red.any()


def hydro_label(draw, x, y, size=17):
    for index in "123":
        x = sigma(draw, x, y, index, size=size, fill=GREY) + 4
        if index != "3":
            draw.text((x, y), "=", font=ImageFont.truetype(SERIF_UP, size), fill=GREY, anchor="lm")
            x += 20
    return x


def frame(p, azimuth, label):
    surface = yield_surface(p)
    plotter.add_mesh(surface, color="white", show_edges=True, edge_color=RED, line_width=1.6,
                     lighting=False, name="surface")
    a, e = np.radians(azimuth), np.radians(18.0)
    plotter.camera.focal_point = (0.0, 0.0, 0.0)
    plotter.camera.position = (4000.0 * np.cos(e) * np.cos(a), 4000.0 * np.cos(e) * np.sin(a), 4000.0 * np.sin(e))
    plotter.camera.up = (0.0, 0.0, 1.0)
    image = Image.fromarray(plotter.screenshot(return_img=True))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 712, 800, 800), fill="white")   # the open Mises cylinder runs under the text
    mono = ImageFont.truetype(MONO, 16)
    draw.text((40, 728), label, font=mono, fill=NAVY)
    draw.text((40, 754), "F = %.2f   G = %.2f   H = %.2f   K = %.2f" % tuple(p), font=mono, fill=NAVY)
    draw.text((760, 754), "misfit %.3f" % misfit(p), font=mono, fill=RED, anchor="ra")
    rendered = image.copy()
    for index, tip in TIPS.items():
        point = np.array(tip) * 1.17
        x, y = screen(point)
        if not hidden(surface, point) and clear(rendered, (x - 14, y - 14, x + 20, y + 16)):
            sigma(draw, x, y, index)
    width = hydro_label(ImageDraw.Draw(Image.new("RGB", (1, 1))), 0, 0)
    closed = radius(np.array([hydro, -hydro]), p).max() < 900.0
    for end in (hydro * 930.0, -hydro * 930.0) if closed else ():
        x, y = screen(end)
        if hidden(surface, end) or not (90 < y < 700):
            continue
        start = x + 16 if x < 400 else x - 16 - width
        if 10 < start and start + width < 790 and clear(rendered, (start, y - 12, start + width, y + 14)):
            hydro_label(draw, start, y)
            break
    return image.crop((0, 50, 800, 800))


# hold the first guess, glide from one improvement to the next, hold the result; one full turn
per_step = max(3, round(84 / (len(steps) - 1)))
schedule = [(steps[0], "von Mises: first guess (K = 0)")] * 29   # about 2 s
for k in range(len(steps) - 1):
    for j in range(1, per_step + 1):
        t = (j / per_step) ** 2 * (3.0 - 2.0 * j / per_step)
        schedule.append(((1.0 - t) * steps[k] + t * steps[k + 1], "step %2d" % (k + 1)))
schedule += [(steps[-1], "identified")] * 26
frames = [frame(p, -50.0 + 360.0 * i / len(schedule), label) for i, (p, label) in enumerate(schedule)]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT_GIF.parent.mkdir(parents=True, exist_ok=True)
frames[-1].save(OUT.with_suffix(".png"))
small = [f.resize((640, 600), Image.Resampling.LANCZOS) for f in frames]
small[0].save(OUT.with_suffix(".webp"), save_all=True, append_images=small[1:], duration=70, loop=0, quality=50, method=4)
palette = frames[len(frames) // 2].quantize(colors=48, method=Image.Quantize.MEDIANCUT)
quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
quantized[0].save(OUT_GIF, save_all=True, append_images=quantized[1:], duration=70, loop=0, optimize=True)
print(len(frames), "frames ->", OUT.with_suffix(".webp"), "and", OUT_GIF)
