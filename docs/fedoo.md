---
title: fedoo — Nonlinear Finite Element Analysis in Python
description: fedoo is an open-source Python finite element library for nonlinear mechanics, with periodic homogenization, finite-strain solid / beam / shell elements, contact, and PGD model reduction. Native coupling to simcoon constitutive models for advanced material behaviour.
keywords:
- fedoo
- finite element analysis
- FEM
- Python finite element
- nonlinear mechanics
- finite strain
- periodic homogenization
- representative volume element
- RVE
- PGD
- proper generalized decomposition
- model reduction
- beam elements
- shell elements
- solid mechanics
- heterogeneous materials
- multiscale
hide:
- navigation
- toc
---

# fedoo — Nonlinear Finite Element Analysis in Python

<div class="render-pair render-band">
<figure>
<a href="https://3mah.github.io/fedoo-docs/stable/examples/contact/ipc_tube_compression.html"><img class="render-pair__tube" src="/assets/videos/fedoo_tube_compression.webp?v=6" alt="Animation: an elasto-plastic steel tube, cut away to show its wall, folds into an accordion under axial compression" loading="lazy"></a>
<figcaption><strong>Tube crushing</strong> — axisymmetric, finite strain, IPC self-contact, simcoon EPICP plasticity. Colour: equivalent plastic strain.</figcaption>
</figure>
<figure>
<a href="https://3mah.github.io/fedoo-docs/stable/examples/plasticity/torsion_test.html"><img src="/assets/videos/fedoo_torsion.webp?v=6" alt="Animation: a neo-Hookean square bar clamped on the left is twisted by one and a quarter turns by a rigid grip, then released; its faces wind into helicoids" loading="lazy"></a>
<figcaption><strong>Finite-strain torsion</strong> — a neo-Hookean bar (simcoon <code>NEOHC</code>) twisted by 1.25 turns through a <code>RigidTie</code> grip, updated Lagrangian. Colour: von Mises stress.</figcaption>
</figure>
<p class="render-band__credit">Replayed in Blender (<code>bpy</code>, Cycles) in the satin-steel studio look of the home-page gyroids · scripts in <a href="https://github.com/3MAH/3mah.github.io/tree/master/scripts/renders"><code>scripts/renders/</code></a></p>
</div>

<div class="feature feature--left">
<img class="feature__media lib-visual is-clear" src="/assets/images/index/fedoo/fedoo_periodic_homog.png" alt="Shear stress in a periodic Kelvin cell computed with fedoo">
<div class="feature__body"><img class="lib-logo" src="/assets/images/logo_fedoo/fedoo_wordmark.png" alt="fedoo">
<p class="feature__excerpt">fedoo is an open-source Python finite element library for solid and structural mechanics, with a focus on heterogeneous materials. Its modular design makes it easy to customise while maintaining computational efficiency. It combines a nonlinear solver with finite-strain material models from simcoon and tools for periodic homogenization and multiscale modelling.</p>
<p><a class="md-button md-button--primary" href="https://3mah.github.io/fedoo-docs/stable/">View Documentation</a></p></div>
</div>

## Main features

* **Interactive post-processing** with the PyVista-based fedoo viewer. Inspect fields on the deformed mesh, step through saved frames, and save or reopen results in the native HDF5-based FDH5 (`.fdh5`) format.
* **Static and dynamic analysis** with adaptive stepping for nonlinear statics, implicit and explicit time integration for dynamics, and solvers for modal analysis and linear buckling.
* **Solid and structural elements** for 2D, axisymmetric and 3D continuum models, as well as beams, plates, shells, laminates and cohesive interfaces.
* **Small- and finite-strain mechanics** with total and updated Lagrangian formulations for finite strain, and simcoon integration for nonlinear material models such as plasticity, hyperelasticity and viscoelasticity.
* **Contact and constraints** with incremental potential contact (IPC) in 2D and 3D, including friction and self-contact, plus penalty contact, rigid bodies, rigid ties and multipoint constraints.
* **Homogenization and multiscale analysis** with periodic boundary conditions, automatic extraction of homogenized tangent stiffness and FE² analysis.
* **Thermal and coupled analyses** for heat transfer, monolithic thermomechanical coupling and finite-strain poromechanics.
* **Extensible Python scripting** for defining custom weak forms and solving them with the standard assembly and solver tools.
* **Mesh and results interchange** with support for standard mesh formats such as Gmsh and VTK, and VTK export for results.

## Install

=== "conda"

    ```bash
    conda install -c conda-forge -c set3mah fedoo
    ```

=== "pip"

    ```bash
    pip install "fedoo[all]"
    ```

## Documentation

<div class="doc-links" markdown>
[:octicons-download-16: Installation](https://3mah.github.io/fedoo-docs/stable/install.html){ .md-button }
[:octicons-rocket-16: Quick start](https://3mah.github.io/fedoo-docs/stable/quick_start.html){ .md-button }
[:octicons-book-16: User guide](https://3mah.github.io/fedoo-docs/stable/overview.html){ .md-button }
[:octicons-image-16: Examples](https://3mah.github.io/fedoo-docs/stable/examples/index.html){ .md-button }
</div>

## Featured examples

--8<-- "examples_fedoo.md"

[:octicons-image-16: All examples of the 3MAH stack](examples.md){ .md-button .md-button--primary }
[:octicons-arrow-left-16: Back to 3MAH](index.md){ .md-button }

## Research highlights

<figure class="gallery gallery--3">
<a href="/assets/images/about/fedooBeams.png"><img src="/assets/images/about/fedooBeams.png" alt="Simulation of an assembly of beams" loading="lazy"></a>
<a href="/assets/images/about/sigxyyarns.png"><img src="/assets/images/about/sigxyyarns.png" alt="Simulation of damage in composite materials (yarns shown) using Periodic boundary conditions and PGD model reduction" loading="lazy"></a>
<a href="/assets/images/about/shearPerio.png"><img src="/assets/images/about/shearPerio.png" alt="Simulation of periodic architectured materials response using Periodic boundary conditions" loading="lazy"></a>
<figcaption>Examples of Finite Element simulations using fedoo: <code>Beam network</code>, <code>damage in composites</code>, and <code>architectured materials</code>.</figcaption>
</figure>
