# NodeBridge

**A cross-DCC procedural compiler for Blender.**

Build a procedural system once in Blender. NodeBridge reads the node tree, works out what it *does*, and generates a Python script that rebuilds an equivalent **native, editable** procedural system in **Houdini** or **Unreal Engine 5**. It does not export baked geometry.

> **Do not translate node names. Translate procedural meaning.**
> Source nodes are syntax. NodeBridge's Semantic IR represents meaning. Target backends decide the implementation.

![NodeBridge panel in Blender's Geometry Node editor](docs/images/nodebridge_npanel_houdini.jpg)

*The NodeBridge sidebar in Blender 4.5 after Analyze and Generate on the bundled scatter example.*

---

## What it does

| You build in Blender | NodeBridge generates | You get |
| --- | --- | --- |
| Geometry Nodes | Houdini Python (`hou`) | A SOP network in a new `/obj` geo node, with your group inputs as live parameters |
| Geometry Nodes | Unreal Editor Python | A PCG graph asset (surface sampler, transform points, mesh spawner, ...) |
| Shader nodes | Houdini Python | A MaterialX network in `/mat` (Karma) |
| Shader nodes | Unreal Editor Python | A Material asset with Scalar / Vector parameters |
| Compositor | Houdini Python | A COP2 network in `/img` |
| Compositor | Unreal Editor Python | An unbound Post Process Volume (bloom, grading, vignette) |

The workflow inside Blender is: **Analyze, Generate, Copy, Paste into the target, Run.**

### Equivalent is not identical

Every translated operation is classified. The report and the panel show the counts, and the generated network carries notes on anything that is not exact.

| Class | Meaning | Example |
| --- | --- | --- |
| **EXACT** | The target reproduces the source behaviour to a very high degree. | Transform Geometry becomes an `xform` SOP with converted axes. |
| **EQUIVALENT** | The procedural intent is preserved; implementation details or samples differ. | Distribute Points on Faces becomes a Scatter SOP: same density, different random positions. |
| **APPROXIMATE** | The target produces a similar result but not the full behaviour. | Blender's Noise Texture becomes Houdini fractal `noise()`: a similar look, but not the same pattern. |
| **UNSUPPORTED** | No reliable translation exists yet. A placeholder and a note are generated. Nothing is dropped silently. | Mesh extrusion in Unreal PCG (PCG works on points, not meshes). |

NodeBridge does **not** promise vertex-identical or pixel-identical results between applications. For most systems you get a *semantically equivalent procedural system* that you can keep editing natively.

---

## Install the Blender add-on

Requirements: **Blender 4.2 LTS or newer** (tested on 4.2 LTS, 4.5 LTS, and 5.2 LTS). The source-node registry covers Blender 5.3, plus experimental entries for Blender 5.4 alpha and the Unreal Engine 5.9 preview. Houdini 20.x materials stay on MaterialX Standard Surface. Houdini 21 and newer write OpenPBR Surface. No other dependencies.

1. Build the add-on zip from a checkout. Blender is not required for the build:

   ```bash
   python tools/build_addon.py
   ```

   This writes `dist/nodebridge-0.5.0.zip`.

   The same zip is checked in at [`release/nodebridge-0.5.0.zip`](release/nodebridge-0.5.0.zip). CI rebuilds it with `python tools/build_addon.py`, fails if `release/nodebridge-0.5.0.zip` differs from `src/nodebridge`, and uploads that build as the `nodebridge-addon` artifact.

2. In Blender, open **Edit > Preferences > Get Extensions**.
3. Click the **⌄** menu in the top-right corner and choose **Install from Disk…**
4. Select `nodebridge-0.5.0.zip`. NodeBridge is installed and enabled.

You can also drag the zip into the Blender window. Blender itself validates the package (`blender --command extension validate dist/nodebridge-0.5.0.zip`).

The previous add-on zip remains at `release/nodebridge-0.4.0.zip`. This repository does not publish a GitHub Release by itself.

Library install from a checkout, with the optional OpenUSD extra when you want stage inspection:

```bash
python -m pip install -e ".[dev]"
python -m pip install -e ".[usd]"
```

## Use it: Blender to Houdini

1. Select an object that has a **Geometry Nodes** modifier. You can work from the **3D Viewport** or the **Geometry Node Editor**.
   *To try it without your own scene, open [`examples/nodebridge_examples.blend`](examples/nodebridge_examples.blend). It contains the four example systems. `examples/blender/build_examples.py` is how that file is rebuilt.*
2. Press **N** to open the sidebar, then click the **NodeBridge** tab. The same panel is in the 3D Viewport and the node editor.
3. **Source** shows what was detected: `Geometry Nodes`, the tree name, and the object and modifier it belongs to. Leave it on **Auto**, or force Geometry Nodes / Shader / Compositor.
4. **Target**: choose **Houdini**.
5. Click **Analyze Graph**. The panel shows the number of nodes analyzed and operations detected, the Exact / Equivalent / Approximate / Unsupported counts, and a warnings list. **Open Report** and **Copy Report** give you the full translation report.
6. Click **Generate Code**. A preview of the generated *Houdini Python* appears.
7. Click **Copy Code**. (**Save .py** writes the script to a file instead; **Open** shows it in Blender's Text Editor.)
8. In Houdini, open **Windows > Python Source Editor**, paste the code, and click **Apply**. You can also paste it into **Windows > Python Shell**.
9. A new geo node such as `/obj/nb_scatter_rocks` appears, containing a native SOP network. Your Blender group inputs (Density, Seed, ...) are on that node's **NodeBridge** parameter tab and drive the SOPs through channel references.
10. If the Blender modifier used the object's own mesh, the network starts from a placeholder grid sized like the Blender object. Point the **Object Merge** at your object, then enable **Use Source Object** on the geo node.

Equivalent and approximate operations are marked with sticky notes in the network. Any SOP parameter that your Houdini version names differently is printed as a `NodeBridge warning:` line instead of stopping the script.

## Use it: Blender to Unreal Engine 5

Steps 1 to 7 are the same, with **Target** set to **Unreal Engine 5**. Then:

1. Enable the **Python Editor Script Plugin**, and for Geometry Nodes also the **PCG** plugin.
2. Click **Save .py** in Blender. In Unreal, choose **Tools > Execute Python Script…** and pick the file. (Pasting into the Output Log's Python console also works where your editor version accepts multi-line input.)
3. A new asset appears under `/Game/NodeBridge`: `PCG_<Name>`, `M_<Name>`, or, for compositor trees, a Post Process Volume in the level. Existing assets are never overwritten.
4. Exposed Blender parameters appear as named **controls** at the top of the script (for example `DENSITY = 4.0`). Edit them and run the script again. Values derived from them stay expressions such as `FLOORS * FLOOR_HEIGHT`.
5. Set `SPAWN_PCG_VOLUME = True` at the top of the script to also place a PCG Volume that uses the new graph.

The PCG Python API is experimental (UE 5.4+). Generated scripts only call documented editor APIs. Anything your editor version does not expose is logged as a `NodeBridge:` warning instead of being faked.

## Publish an OpenUSD bundle

USD is an evaluated scene you can open in another DCC. It is not a third target next to Houdini and Unreal, and it does not contain the executable node tree. The bundle keeps both:

* the USD scene Blender exported from the evaluated object
* the Graph IR, Semantic IR, translation report, and optional native script NodeBridge already produces

1. Select the object with the Geometry Nodes modifier. In `examples/nodebridge_examples.blend`, that is **Building**.
2. In the **NodeBridge** sidebar, set **Target** to **Houdini** (or Unreal) and click **Analyze Graph**.
3. Open the **OpenUSD** section. Leave **Scope** on **Generator Object**. Leave **Include Native Target Script** on if the bundle should contain the generated script. **Layered USD** is available only when `pxr` imports.
4. Click **Export USD Bundle** and choose `Building.nodebridge`.

The folder contains `scene.usdc`, `procedural/source.graph.json`, `procedural/generator.semantic.json`, the report, `procedural/houdini.py` when the script was included, and `manifest.json`. Open `scene.usdc` in a USD reader. Run the Python file in Houdini or Unreal to rebuild the procedural system. Changing a parameter there does not edit the imported USD mesh, and importing the USD mesh does not rebuild the node tree.

Without Blender, `nodebridge usd package` only wraps a USD file you already have. `examples/openusd/cube.usda` is a stand-in cube for that command, not the building mesh. Details, the manifest, and the commands are in [docs/openusd_integration.md](docs/openusd_integration.md) and [docs/bundle_schema.md](docs/bundle_schema.md).

---

## What the generated code looks like

Generated scripts are meant to be read and maintained: one block per operation, the source node named in a comment, readable VEX, and no destructive changes to existing scene content.

```python
# Scatter Rocks: SCATTER [EQUIVALENT] -> scatter SOP  (Blender: GeometryNodeDistributePointsOnFaces)
scatter_rocks = nb_create(geo, "scatter", "scatter_rocks")
scatter_rocks.setInput(0, in_geometry)
nb_set(scatter_rocks, "forcetotal", 0)
nb_expr(scatter_rocks, "densityscale", 'ch("../density")')
nb_expr(scatter_rocks, "seed", 'int(ch("../seed"))')
```

```python
# Random Scale: RANDOM_TRANSFORM [EQUIVALENT] -> PCGTransformPointsSettings
random_scale, random_scale_settings = nb_pcg_node(graph, "PCGTransformPointsSettings", 1200, 0)
nb_edge(graph, remove_sparse_areas_geometry_filter, ['Out'], random_scale, ['In'])
nb_prop(random_scale_settings, "uniform_scale", True)
nb_prop(random_scale_settings, "scale_min", unreal.Vector(SCALE_MIN, SCALE_MIN, SCALE_MIN))
```

| Generated Houdini Python | Translation report |
| --- | --- |
| ![Generated Houdini script in Blender's Text Editor](docs/images/nodebridge_generated_houdini_code.jpg) | ![Translation report](docs/images/nodebridge_analysis_report.jpg) |
| **Unreal target (PCG)** | **Shader to Unreal Material** |
| ![Panel with Unreal target](docs/images/nodebridge_npanel_unreal.jpg) | ![Shader editor with Unreal target](docs/images/nodebridge_shader_unreal.jpg) |

The building and compositor examples, captured in Blender 5.2.2 LTS. Blender 5.2 keeps the Concrete material as a node tree, so the building panel counts that shader as well.

| Building, target Houdini | Building, target Unreal Engine 5 |
| --- | --- |
| ![NodeBridge on the building example, target Houdini](docs/images/nodebridge_building_houdini.jpg) | ![NodeBridge on the building example, target Unreal](docs/images/nodebridge_building_unreal.jpg) |
| 22 exact, 4 equivalent. Generate writes 361 lines of Houdini Python. | 5 exact, 4 equivalent, 5 approximate, 11 unsupported. PCG does not model the mesh, and the panel lists each gap. |
| **Compositor, target Unreal Engine 5** | |
| ![NodeBridge on the compositor example, target Unreal](docs/images/nodebridge_compositor_unreal.jpg) | Glare, color grade, and the vignette are approximate. Exact 0, equivalent 2, approximate 3. |

Complete generated scripts and expected reports for all four examples are in [`examples/`](examples/):

| Example | Blender system | Houdini | Unreal |
| --- | --- | --- | --- |
| [Scatter](examples/scatter/) | ground plane, Distribute Points on Faces, noise coverage mask, random scale and rotation, instanced rocks with a material | 10 exact, 9 equivalent, 2 approximate, 0 unsupported | 4 / 9 / 8 / 0 |
| [Building](examples/building/) | grid footprint, extruded mass, floor slabs stacked from a nested node group, randomized windows on walls | 21 / 3 / 0 / 0 | 4 / 3 / 5 / 11 (PCG has no mesh modelling) |
| [Shader](examples/shader/) | noise, color ramp, roughness modulation, bump, a labeled Value node as a parameter | 4 / 3 / 1 / 0 | 4 / 2 / 2 / 0 |
| [Compositor](examples/compositor/) | render layer, glare, color balance, vignette (ellipse mask + blur + multiply), composite | 0 / 1 / 4 / 0 | 0 / 2 / 3 / 0 |

---

## How it works

```mermaid
flowchart LR
    tree[Blender node tree] --> parser[Blender parser]
    parser --> graphIR[Graph IR]
    graphIR --> normalize["Normalize: reroutes, mutes, dead nodes"]
    normalize --> lift["Lift: node syntax to semantic ops"]
    lift --> semanticIR[Semantic IR]
    semanticIR --> rewrite["Rewrite rules: RandomTransform, SpatialNoiseMask, folding"]
    rewrite --> capability["Capability resolver: EXACT ... UNSUPPORTED"]
    capability --> houdini[Houdini backend]
    capability --> unreal[Unreal backend]
    houdini --> hcode[Houdini Python]
    unreal --> ucode[Unreal Editor Python]
```

* **Graph IR** keeps the source structure: nodes, sockets, links, defaults, interfaces, nested groups and modifier values.
* **Semantic IR** says what the graph does: `SCATTER`, `INSTANCE`, `RANDOM_TRANSFORM`, `NOISE`, `MAP_RANGE`, ... The Blender node types are kept only as provenance.
* **Rewrite rules** recognize multi-node idioms. For example, *Distribute Points → Instance on Points → Rotate Instances with a random value* becomes *Scatter → RandomTransform → Instance*, which maps directly onto Houdini point attributes and onto Unreal's Transform Points ranges.
* **Backends** register translators per operation. Each translator carries its confidence, implementation and limitations, and the [support matrix](docs/support_matrix.md) is generated from that metadata.
* **Fields** have no SOP equivalent, so they are compiled to VEX in Attribute Wrangles. The VEX is evaluated in Blender's Z-up frame, with explicit conversion at the boundary.
* **Centralized conversion layers** handle coordinate systems (handedness, up axis, Euler orders, Unreal rotators, UV origin, normal-map convention), units (meters to Unreal centimeters, radians to degrees, frames) and **deterministic randomness** (`random(seed, id)`, identical in Python and VEX).

Read [docs/architecture.md](docs/architecture.md) for the full design.

---

## Current support

The real current lists are generated from code: [docs/support_matrix.md](docs/support_matrix.md) (every semantic operation against every target).

**Blender nodes lifted to semantic operations**

* **Geometry Nodes:** Group Input/Output, nested node groups, Join Geometry, Transform Geometry, Set Position, Position, Normal, Index, ID, Value / Integer / Boolean / Vector / Color / String inputs, Math, Vector Math, Clamp, Float to Integer, Map Range, Compare, Boolean Math, Switch, Mix, Color Ramp, Combine/Separate XYZ, Noise Texture, Voronoi Texture, Random Value, Distribute Points on Faces, Instance on Points, Realize Instances, Rotate/Scale/Translate Instances, Set Material, Mesh Cube/Grid/UV Sphere/Ico Sphere/Cylinder/Cone/Line/Circle, Curve Line/Circle/Spiral, Curve to Mesh, Resample Curve, Mesh to Curve, Mesh to Points, Extrude Mesh, Subdivide Mesh, Subdivision Surface, Delete Geometry, Separate Geometry, Mesh Boolean, Geometry Proximity, Raycast, Object Info, Collection Info, Named Attribute, Store Named Attribute, Align Euler/Rotation to Vector. Simulation, Repeat and For Each zones are reported as unsupported.
* **Shader:** Material Output, Principled BSDF, Diffuse BSDF, Emission, Mix/Add Shader, Image Texture, Texture Coordinate, UV Map, Geometry, Mapping, Bump, Normal Map, Noise, Voronoi, Gradient/Checker/Wave, Color Ramp, Math, Vector Math, Mix, Map Range, Clamp, Invert, Hue/Saturation, Gamma, Bright/Contrast, RGB to BW, Separate/Combine Color, Value and RGB (labeled ones become parameters).
* **Compositor:** Render Layers, Image, Composite, Viewer, Glare (Houdini: approximate glow), Color Balance, Ellipse Mask, Blur, Mix, Bright/Contrast, Hue/Saturation, Gamma, Exposure, Lens Distortion, Invert, RGB, Value, Math. The ellipse-mask vignette is recognized and, on Houdini, built as a circle, a blur, and a multiply.

Any other node becomes an `UNSUPPORTED_OPERATION`: it is reported, and a placeholder keeps the target network connected. Nodes added in Blender 5.3, and the experimental Blender 5.4 and Unreal Engine 5.9 preview entries, are recorded in the source-node registry with the sockets taken from those releases. A registered node that has no lifter is reported by name and version instead of being treated as unknown.

**Versions the registry covers**

* **Blender 5.3** (released 10 November 2026): new Geometry Nodes, shader nodes that moved into the shader editor, EEVEE material lighting nodes, Principled dispersion inputs, Glass BSDF anisotropy, Curve to Mesh miter inputs, Realize Instances Preserve Normals, and the Import PLY output rename.
* **Blender 5.4 alpha** (developed on `main`, not a release): Get Bone Names, Delaunay Triangulation, Grease Pencil Material Info, OpenPBR BSDF, and the Deactivate Voxels Set Background Value input. These entries are experimental and expected in 5.4.
* **OpenPBR Surface:** Principled BSDF and OpenPBR BSDF map onto MaterialX `open_pbr_surface` (MaterialX 1.39) and the Houdini VOP `mtlxopen_pbr_surface` (Houdini 21). OpenUSD reads that MaterialX node. Houdini 20.x still gets Standard Surface.
* **Unreal Engine 5.9 preview:** the PCG Concave Hull node is registered by the display name in the preview notes. The settings class and sockets were not published there.

---

## What has been verified, and what has not

* **Blender side (verified):** the parser, the add-on UI, the operators and the extension package were run in real **Blender 4.2.23 LTS and 4.5.14 LTS**, both in background and in the GUI. The clipboard copy was checked against the system clipboard. Node socket identifiers and properties were probed in both versions. The same background checks, and the GUI operators used for the screenshots above, were run again in **Blender 5.2.2 LTS**. Compositor sockets that 5.2 moved onto menus (Glare type and quality, the composite group output) were probed there. The 5.3 and 5.4 registry entries were taken from the release notes and from `node_declare` on `blender-v5.3-release` and `main`. They were not executed in a Blender 5.3 or 5.4 build.
* **Generated code (structurally verified):** every generated Houdini and Unreal script is parsed, then executed against recording stand-ins for `hou` and `unreal` (in `tests/fakes/`). Those stand-ins check call shapes, wiring and pin labels.
* **Not yet verified in a live Houdini or Unreal session.** No Houdini or Unreal licence was available while building 0.3 or 0.4. API usage follows the documented `hou` and Unreal Python APIs, and version-sensitive calls are guarded. Some SOP / COP2 parameter names and Unreal PCG property names may differ in your version: the script reports them as warnings instead of failing. That gap is recorded in [examples/live_sessions.md](examples/live_sessions.md). Running the four examples in real Houdini 20.x and Unreal 5.4+ is the top item on the [roadmap](docs/roadmap.md). The 0.4 USD bundle does not substitute for that run.
* **OpenUSD (0.4):** bundle manifests, path checks, and CLI packaging are tested in Python. Stage inspection, layered references, custom data, and comparison are tested with `usd-core` 26.11 (`pxr`) on CPython 3.12. `usdchecker` is not part of that wheel and was not run. A live Blender `wm.usd_export` run is implemented and covered by `tests/blender/run_in_blender.py`; it runs when `NODEBRIDGE_BLENDER` is set and was not run in an environment without Blender.
* **Randomness:** the NodeBridge hash is identical in Python and VEX. The test suite compiles the generated VEX library as C and compares it with Python. Blender's own random sequence is not reproduced, so random-dependent operations are classified EQUIVALENT.

## Known limitations

* PCG works on point data. Mesh modelling operations (extrude, booleans, curves, subdivision) and arbitrary per-point field expressions are UNSUPPORTED on Unreal. Instance geometry becomes an engine basic shape or a named Static Mesh asset.
* Exposed parameters are live Houdini spare parameters. On Unreal they are script-level controls (PCG graph parameters cannot be created reliably from Python yet). Material parameters are real Material parameters.
* Node groups become Houdini subnets with promoted parameters, unless fields cross the group boundary (then they are inlined). On Unreal, groups are inlined.
* Noise and Voronoi patterns differ numerically from Blender's (APPROXIMATE).
* Simulation, Repeat and For Each zones, matrix sockets, menu switches, edge-domain attributes, volume shading and displacement are not translated.
* Houdini compositing targets COP2, not Houdini 20.5's Copernicus. Glare is an approximate glow (lumakey, bright, blur, over). The vignette is a blurred circle multiplied over the image. Lens distortion and a general color-correction node still have no COP2 translator. Unreal compositing is limited to Post Process Volume settings.
* On Unreal, mesh modelling (extrude, curves, subdivision) stays unsupported. The extruded building is a Houdini result. The report says so in one sentence. PCG parameters are still script-level constants until a live Unreal session confirms that API.
* USD export is Blender's evaluated scene, not a reconstruction of the node tree. Per-face Geometry Nodes provenance is not available, so the manifest maps the asset, not each face. Shader translation is still the Houdini MaterialX network script or the Unreal Material script. NodeBridge does not write a `.mtlx` file or a UsdShade network in 0.4.

---

## Command line and development

The compiler is pure Python (3.11+) with no dependencies. It does not import `bpy` or `pxr`. The add-on and the USD export adapter import `bpy` only while Blender is running.

```bash
python -m pip install -e ".[dev]"
python -m pytest                                    # 145 passed, 1 skipped without NODEBRIDGE_BLENDER when usd-core is installed
NODEBRIDGE_BLENDER=/path/to/blender python -m pytest tests/test_blender_integration.py

nodebridge analyze  examples/scatter/scatter.graph.json --target houdini
nodebridge generate examples/scatter/scatter.graph.json --target unreal -o scatter_unreal.py
nodebridge capabilities --markdown
nodebridge usd validate /tmp/Building.nodebridge
```

`usd inspect`, `usd package`, and `usd compare` are documented in [docs/openusd_integration.md](docs/openusd_integration.md). `package` copies an existing USD file. It does not evaluate a `.graph.json`.

Graph IR fixtures are exported from Blender with the add-on's **Advanced > Debug Output** option, or with `tests/blender/run_in_blender.py --export-fixtures DIR`. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add operations, lifters, translators and backends.

NodeBridge works without any AI service. An optional `TranslationFallbackProvider` interface exists for future suggestion tools. Its output only appears as a suggestion in the report and is never executed (default: `None`).

## Documentation

* [Architecture](docs/architecture.md)
* [OpenUSD integration](docs/openusd_integration.md)
* [Bundle schema](docs/bundle_schema.md)
* [Support matrix](docs/support_matrix.md) (generated)
* [Roadmap](docs/roadmap.md)
* [Repository audit for the 0.3 rebuild](docs/audit.md)
* [Contributing](CONTRIBUTING.md)

## Related work

[TopoTopo](https://topotopo.dev/) cooks a JSON node graph into geometry and exports that geometry to Blender, Houdini, and Unreal. NodeBridge reads a Blender node tree and generates an editable native graph in Houdini or Unreal.

## License

MIT. See [LICENSE](LICENSE).
