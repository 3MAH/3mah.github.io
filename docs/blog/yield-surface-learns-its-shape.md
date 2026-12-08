---
title: A yield surface learns its shape
description: Inverse identification of the yield surface of an anisotropic foam with simcoon — a Deshpande-Fleck-Ashby criterion fitted on noisy yield points, drawn as a wireframe at each step of the optimizer.
keywords:
- inverse identification
- yield surface
- Deshpande-Fleck-Ashby
- foam plasticity
- anisotropic yield criterion
- simcoon
hide:
- navigation
---

# A yield surface learns its shape

*December 2026 · simcoon 2.7*

<figure class="figure" markdown>
![A wireframe yield surface starts as the open von Mises cylinder, closes and stretches into a tilted cigar that passes through a cloud of measured yield points](/assets/videos/simcoon_dfa_identification.webp){ loading=lazy width=640 }
<figcaption>The yield surface of a foam in the space of the principal stresses (σ₁, σ₂, σ₃); the dashed line is the hydrostatic axis σ₁ = σ₂ = σ₃. The dots are the measured yield points; the wireframe is the model, redrawn at each improvement found by the optimizer.</figcaption>
</figure>

## What the animation shows

A metal yields when its *deviatoric* stress is large enough: pressure alone never makes it
flow, and its yield surface is an open cylinder. A **foam** is different. Its cells collapse
under pressure, so it also yields in pure compression, and its yield surface is **closed**:
an egg in the space of the three principal stresses $(\sigma_1, \sigma_2, \sigma_3)$.

The Deshpande-Fleck-Ashby (DFA) criterion describes that egg with a quadratic form,

$$
\sigma_\mathrm{eq} = \sqrt{\boldsymbol\sigma : \mathbf{P}(F, G, H, L, M, N, K) : \boldsymbol\sigma}
\;\le\; \sigma_Y ,
$$

where $F$, $G$, $H$ set the anisotropy, as in Hill's criterion, and $K$ sets the sensitivity
to pressure. With $K = 0$ the surface opens up again into Hill's cylinder.

The question of the animation is the inverse one: **given yield points measured on a foam,
which $F$, $G$, $H$ and $K$ does it have?**

1. Seventy yield points are "measured" along random loading directions on a hidden,
   anisotropic foam, with 3 % of noise.
2. The model starts from von Mises ($F = G = H = 1/2$, $K = 0$): the open cylinder around the
   hydrostatic axis, held for two seconds. It cannot reach the points measured in compression.
3. `simcoon.identify.identification` searches the four parameters. Each time it finds a
   better candidate the surface is redrawn, until it passes through the cloud.

The identified parameters are $F = 0.19$, $G = 1.01$, $H = 0.47$, $K = 0.55$, for a hidden
foam at $0.20$, $1.00$, $0.45$, $0.55$. The remaining misfit, 3 %, is the noise of the measurements.

## The script

The identification itself is short: a function that gives the surface, a misfit, and one
call.

```python
import numpy as np
import simcoon as sim
from simcoon.identify import identification
from simcoon.parameter import Parameter

sigma_Y = 300.0  # MPa


def radius(directions, p):
    """Norm of the principal stresses at yield along unit directions, for p = (F, G, H, K)."""
    props = np.array([p[0], p[1], p[2], 1.5, 1.5, 1.5, p[3]])  # F, G, H, L, M, N, K
    return np.array([sigma_Y / sim.DFA_stress(np.array([*d, 0, 0, 0]), props) for d in directions])


# "experiments": 70 yield points of an anisotropic foam, with 3 % of noise
rng = np.random.default_rng(7)
d = rng.normal(size=(70, 3))
d /= np.linalg.norm(d, axis=1)[:, None]
r_exp = radius(d, [0.20, 1.00, 0.45, 0.55]) * (1 + 0.03 * rng.normal(size=70))


def misfit(p):
    return np.sqrt(np.mean((r_exp / radius(d, p) - 1) ** 2))


parameters = [Parameter(i, bounds=b) for i, b in enumerate([(0.05, 2.0)] * 3 + [(0.0, 4.0)])]
result = identification(misfit, parameters, x0=[0.5, 0.5, 0.5, 0.0], seed=3)  # from von Mises
print(result.x, misfit(result.x))  # [0.19 1.01 0.47 0.55] 0.030
```

Three things do the work:

- **`sim.DFA_stress`** evaluates the criterion. Because it is homogeneous of degree one, the
  surface along a unit direction $\mathbf{d}$ is simply at the distance
  $\sigma_Y / \sigma_\mathrm{eq}(\mathbf{d})$ from the origin.
- **`Parameter`** carries the bounds of each unknown.
- **`identification`** runs the optimizer inside those bounds — a differential evolution by
  default, a bounded least-squares with `method="least_squares"` — and writes the result back
  into the parameters.

Replace the synthetic points by your own measurements, and `DFA_stress` by any model of
simcoon (a criterion, or a full simulation with `simcoon.solver.solve`), and the same three
steps identify a material.

## The animation

The wireframe is drawn with [PyVista](https://docs.pyvista.org/): an icosphere whose vertices
are pushed to the yield surface, white faces and red edges for the hidden lines, and the
measurements as small spheres. The optimizer reports each generation through its `callback`,
which is how the intermediate surfaces are collected.

The complete script, animation included, is about a hundred lines:
[`render_simcoon_dfa_identification.py`](https://github.com/3MAH/3mah.github.io/blob/master/scripts/render_simcoon_dfa_identification.py).

## Going further

- [Yield criteria in simcoon](https://3mah.github.io/simcoon-docs/examples/continuum_mechanics/yield_criteria.html)
- [Identification of Chaboche parameters from cyclic tests](https://3mah.github.io/simcoon-docs/examples/identification/chaboche_cyclic_identification.html)
- [Install simcoon](https://3mah.github.io/simcoon-docs/installation.html): `pip install simcoon`
