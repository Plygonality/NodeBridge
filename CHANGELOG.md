# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 0.5.0 - 2026-12-05

Source-node registry for Blender 5.3, experimental Blender 5.4 and Unreal Engine 5.9 preview nodes, and an OpenPBR Surface mapping for materials.

### Added

- Blender 5.3 Geometry Nodes and shader nodes, with sockets read from `node_declare` on `blender-v5.3-release`. This includes the volume grid nodes, Construct Curves, Grease Pencil inputs, NURBS Order and Weight, Combine List, Get Vector Component, Geometry Materials, Set Point Cloud Type, Import SPZ, the shader-editor nodes named in the 5.3 rendering notes (including the string nodes), and the EEVEE Light Accumulation, Light Info, Light Evaluation, and Shadow Raycast nodes.
- Changes inside existing nodes: Curve to Mesh Miter Scale and Miter Scale Limit, Realize Instances Preserve Normals, Sample Grid Tricubic, Import PLY output renamed to Geometry with identifier Mesh, Bone Info envelope outputs, Principled BSDF Transmission Dispersion Scale and Transmission Dispersion Abbe Number, and Glass BSDF Anisotropy, Rotation, and Tangent.
- Experimental entries expected in Blender 5.4, which is still alpha on `main`: Get Bone Names (`45528f6905`), Delaunay Triangulation, Grease Pencil Material Info, OpenPBR BSDF, and the Deactivate Voxels Set Background Value input.
- OpenPBR Surface mapping. Houdini 21 and newer write `mtlxopen_pbr_surface`. Houdini 20.x keeps `mtlxstandard_surface`. The Principled BSDF port map follows Blender 5.3's MaterialX export. MaterialX `open_pbr_surface` (1.39, specification 1.1.2) is the node OpenUSD reads. Unreal maps the overlapping OpenPBR inputs onto Default Lit.
- Unreal Engine 5.9 preview: PCG Concave Hull, recorded by display name only.

### Not in this release

- Bone Info Parent Name. It is on `main` and is not in `blender-v5.3-release` or the 5.4 geometry notes, so it is not registered.
- A PCG settings class, pins, or properties for Concave Hull. The 5.9 preview notes do not publish them. The page titled Unreal Engine 5.9 Release Notes currently serves the 5.8 notes.
- Names for the 5.9 preview Blueprint functions that read or write custom HLSL node source, or that add and validate PCG graph edges. No renamed PCG node is named in those notes.
- Live runs in Blender 5.3, Blender 5.4, Houdini 21, or Unreal Engine 5.9.

## 0.4.0 - 2026-10-30

Optional OpenUSD scene bundles. The compiler is unchanged: Graph IR and Semantic IR still drive Houdini and Unreal code. USD is an evaluated scene plus provenance, not a third procedural backend.

### Added

- A pure-Python bundle (`manifest.json`, Graph IR, Semantic IR, translation report, optional native scripts) that validates without Blender or `pxr`.
- Stable generator, group, and operation ids, separate from content revisions and from the bundle publication hash.
- Blender **Export USD Bundle** in the NodeBridge sidebar. It calls the running Blender's `wm.usd_export` on the evaluated Geometry Nodes object, then restores selection, mode, and visibility.
- CLI: `nodebridge usd inspect`, `validate`, `package`, and `compare`. `analyze`, `generate`, and `capabilities` are unchanged.
- When `pxr` is installed: stage inspection, a layered `scene.usda` that references the geometry layer, namespaced `customData`, and an experimental `UsdProc.GenerativeProcedural` marker that generic DCCs do not evaluate.
- Optional extra `nodebridge[usd]` (`usd-core>=26.11`). The add-on zip does not ship the USD SDK.
- Example scripts regenerated so the header reads NodeBridge 0.4.0. Reports and the support matrix are unchanged. Graph IR fixtures keep the `nodebridge_version` they were exported with.
- [OpenUSD integration](docs/openusd_integration.md) and the [bundle schema](docs/bundle_schema.md).

### Not in this release

- Live Houdini 20.x and Unreal 5.4+ execution of the generated scripts. Still unverified.
- Reconstructing a Geometry Nodes, SOP, or PCG graph from USD geometry.
- A portable `.mtlx` document or a UsdShade translation of the shader backends.
- Custom USD schema plugins, Hydra, or a C++ file-format plugin.

## 0.3.0 - 2026-10-29

First tagged release. The tag to create is `v0.3.0`. `archive/milestone-1` (at `8adf232d`) is an archive marker, not a release.

`pyproject.toml`, `__version__`, `bl_info["version"]`, and `blender_manifest.toml` are `0.3.0`.

### Added

- Blender 4.2+ add-on that reads Geometry Nodes, shader, and compositor trees and generates native Houdini or Unreal Engine 5 Python (#3, #6, #10). The sidebar runs Analyze, Generate, Copy, and Save.
- Graph IR and Semantic IR. Each operation is classified EXACT, EQUIVALENT, APPROXIMATE, or UNSUPPORTED. Unknown nodes are reported and left as connected placeholders.
- Houdini backends for SOP networks, MaterialX materials, and COP2 compositing. Unreal backends for PCG graphs, Material assets, and an unbound Post Process Volume.
- Rewrite rules for multi-node idioms (scatter, random transform, spatial noise mask), VEX for fields, and shared conversion for axes, units, and deterministic randomness.
- CLI: `nodebridge analyze`, `nodebridge generate`, and `nodebridge capabilities`.
- `tools/build_addon.py` and the checked-in add-on zip `release/nodebridge-0.3.0.zip`.
- Scatter, building, shader, and compositor examples, with expected reports and generated scripts for both targets.
- Generated Python, VEX, and HScript keep graph strings inside literals and comments. Bad documents, unknown operations, and recursive groups produce diagnostics. `nodebridge generate` exits 1 on a translation error and does not write a script when the graph has a cycle. The CLI exits 2 on bad input (#9, #10).
- CI runs pytest and Ruff as separate gating jobs, and builds the extension on Blender 4.2, 4.5, and 5.2 (#10).

### Fixed

- A vector constant read as a scalar is the mean of its supplied components. A short vector is padded with `0.0` only when the target is wider. Non-finite components are still replaced with 0, and that warning is unchanged (#11).
- Blender 5.x color balance lift maps to Houdini colorcorrect combined lift (offset + 1). Unreal still receives the offset (#10).
- A compositor group output sets one display flag: Image, otherwise Beauty, otherwise the first colour socket (#10).
- Blender 5.x modifier values are read from `properties.inputs`. Compositor Mix maps to the matching COP2 blend. Viewer nodes are not the composite output. A PCG node with no mesh source connects to the graph input (#9).
