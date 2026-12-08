"""Shared helpers for the fedoo animations rendered with pyvista-blender.

The frames are rendered with a transparent background through Blender
(https://github.com/kmarchais/pyvista-blender), cropped to the union of
their non-transparent pixels and encoded as a looping animated WebP, which
plays everywhere (Safari included) and blends with light and dark themes.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pyvista as pv
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "assets" / "videos"
CACHE_DIR = Path(__file__).resolve().parent / ".cache"


def interpolate_states(times: np.ndarray, states: list[np.ndarray], t: float) -> np.ndarray:
    """Linear interpolation of saved increments at time ``t``."""
    t = float(np.clip(t, times[0], times[-1]))
    i = int(np.searchsorted(times, t, side="right")) - 1
    i = min(max(i, 0), len(times) - 2)
    w = (t - times[i]) / max(times[i + 1] - times[i], 1e-12)
    return (1 - w) * states[i] + w * states[i + 1]


def smoothstep(x: float) -> float:
    x = float(np.clip(x, 0.0, 1.0))
    return x * x * (3.0 - 2.0 * x)


def _alpha_bounds(paths: list[Path], margin: int = 6) -> tuple[int, int, int, int]:
    x0 = y0 = 10**9
    x1 = y1 = -1
    for path in paths:
        alpha = np.asarray(Image.open(path).getchannel("A"))
        ys, xs = np.nonzero(alpha > 2)
        if xs.size:
            x0, y0 = min(x0, xs.min()), min(y0, ys.min())
            x1, y1 = max(x1, xs.max() + 1), max(y1, ys.max() + 1)
    if x1 < 0:
        raise RuntimeError("all frames are fully transparent")
    w, h = Image.open(paths[0]).size
    return max(x0 - margin, 0), max(y0 - margin, 0), min(x1 + margin, w), min(y1 + margin, h)


def encode_webp(
    frames: list[Path], output: Path, fps: int, size: int, quality: int, poster: int = -1,
    background: str | None = None,
    top: int | None = None,
    fade: float = 0.0,
) -> None:
    """Crop to the animated content, fit the longest side in ``size`` px, encode."""
    box = _alpha_bounds(frames)
    if top is not None:  # cut the frames above this row (in render pixels)
        box = (box[0], max(box[1], top), box[2], box[3])
    images = []
    for path in frames:
        img = Image.open(path).convert("RGBA").crop(box)
        scale = size / max(img.size)
        if scale < 1:
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
        if fade:  # soften the top cut: alpha ramps from 0 to 1 over this fraction of the height
            ramp = np.clip(np.arange(img.height) / (fade * img.height), 0.0, 1.0)
            alpha = np.asarray(img.getchannel("A"), dtype=float) * ramp[:, None]
            img.putalpha(Image.fromarray(alpha.astype(np.uint8)))
        if background:  # opaque frames: some browsers show transparent animated WebP on white
            img = Image.alpha_composite(Image.new("RGBA", img.size, background), img).convert("RGB")
        images.append(img)
    output.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        output,
        save_all=True,
        append_images=images[1:],
        duration=round(1000 / fps),
        loop=0,
        quality=quality,
        method=6,
        lossless=False,
    )
    # Static poster for reduced-motion users and link previews
    images[poster].save(output.with_suffix(".png"), optimize=True)
    print(f"{output}  {images[0].size[0]}x{images[0].size[1]}  {output.stat().st_size / 1e6:.2f} MB")


def render_animation(
    make_plotter: Callable[[float], pv.Plotter],
    phases: np.ndarray,
    output: Path,
    *,
    engine: str,
    device: str,
    samples: int,
    fps: int,
    size: int,
    quality: int,
    preview: bool = False,
    encode_only: bool = False,
    poster: int = -1,
) -> None:
    """Render ``make_plotter(phase)`` for every phase and encode the result.

    With ``preview=True`` the frames are rendered with VTK instead of
    Blender (fast, to tune the camera and the colour range). The frames are
    kept in ``.cache/frames/<name>/``, so ``encode_only=True`` re-encodes
    them (size, quality, fps) without rendering again.
    """
    frame_dir = CACHE_DIR / "frames" / (output.stem + ("_preview" if preview else ""))
    frame_dir.mkdir(parents=True, exist_ok=True)
    paths = [frame_dir / f"frame_{k:04d}.png" for k in range(len(phases))]
    if not encode_only:
        for k, (phase, path) in enumerate(zip(phases, paths)):
            pl = make_plotter(float(phase))
            if preview:
                pl.screenshot(str(path), transparent_background=True)
            else:
                pl.blender.render(
                    str(path), engine=engine, device=device, samples=samples, transparent_bg=True
                )
            pl.close()
            print(f"\rframe {k + 1}/{len(phases)}", end="", flush=True)
        print()
    encode_webp(paths, output, fps, size, quality, poster)
