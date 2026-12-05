"""Versioned source-node registry.

Entries are added only from a release note, an application source file, or
an API document. A socket or menu token that was not in that material is
not guessed. ``coverage`` says whether ``sockets`` is the node's declare
list, only the sockets that changed, or empty because the entry records
availability.

Version spans use ``(major, minor)``. A released entry may leave
``introduced`` empty when the node is older than the change being recorded.
An experimental entry sets ``expected`` and is not treated as released.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .openpbr import MATERIALX_OPENPBR_PORTS, MATERIALX_OPENPBR_SINCE, OPENPBR_BSDF_PORTS

GN53 = "https://developer.blender.org/docs/release_notes/5.3/geometry_nodes/"
RENDER53 = "https://developer.blender.org/docs/release_notes/5.3/rendering/"
CYCLES53 = "https://developer.blender.org/docs/release_notes/5.3/cycles/"
EEVEE53 = "https://developer.blender.org/docs/release_notes/5.3/eevee/"
GN54 = "https://developer.blender.org/docs/release_notes/5.4/geometry_nodes/"
REL54 = "https://developer.blender.org/docs/release_notes/5.4/"
GET_BONES = "https://projects.blender.org/blender/blender/commit/45528f6905"
MTLX_SPEC = "https://github.com/AcademySoftwareFoundation/MaterialX/blob/main/documents/Specification/MaterialX.PBRSpec.md"
MTLX_LOG = "https://github.com/AcademySoftwareFoundation/MaterialX/blob/main/CHANGELOG.md"
HOU_OPBR = "https://www.sidefx.com/docs/houdini/nodes/vop/mtlxopen_pbr_surface.html"
UE59 = "https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-preview-release-notes"
_B53 = "https://projects.blender.org/blender/blender/src/branch/blender-v5.3-release/"
_MAIN = "https://projects.blender.org/blender/blender/src/branch/main/"

V53 = (5, 3)
V54 = (5, 4)


def _pair(version: tuple[int, ...] | list[int] | None) -> tuple[int, int] | None:
    if version is None:
        return None
    if len(version) < 2:
        raise ValueError(f"version {version!r} needs a major and a minor component")
    return (int(version[0]), int(version[1]))


@dataclass(frozen=True)
class VersionSpan:
    introduced: tuple[int, int] | None = None
    until: tuple[int, int] | None = None
    status: str = "released"
    expected: tuple[int, int] | None = None

    def released_in(self, version: tuple[int, ...]) -> bool:
        """True when this span includes a released ``(major, minor)``."""
        if self.status != "released":
            return False
        current = _pair(version)
        if self.introduced is not None and current < self.introduced:
            return False
        if self.until is not None and current >= self.until:
            return False
        return True

    def expected_in(self, version: tuple[int, ...]) -> bool:
        return self.status == "experimental" and self.expected == _pair(version)


@dataclass(frozen=True)
class SocketDef:
    name: str
    direction: str
    data_type: str
    identifier: str | None = None
    structure: str | None = None
    since: tuple[int, int] | None = None
    status: str = "released"
    expected: tuple[int, int] | None = None
    previous_name: str | None = None
    availability: str | None = None

    def present_in(self, version: tuple[int, ...]) -> bool:
        current = _pair(version)
        if self.status == "experimental":
            return False
        if self.since is not None and current < self.since:
            return False
        return True


@dataclass(frozen=True)
class MenuChoice:
    socket: str
    token: str
    label: str
    since: tuple[int, int] | None = None

    def present_in(self, version: tuple[int, ...]) -> bool:
        current = _pair(version)
        return self.since is None or current >= self.since


@dataclass(frozen=True)
class TreeUse:
    tree: str
    since: tuple[int, int] | None = None


@dataclass(frozen=True)
class SourceNode:
    id: str
    name: str
    dcc: str
    category: str
    span: VersionSpan = field(default_factory=VersionSpan)
    sockets: tuple[SocketDef, ...] = ()
    menus: tuple[MenuChoice, ...] = ()
    trees: tuple[TreeUse, ...] = ()
    coverage: str = "declare"
    sources: tuple[str, ...] = ()
    notes: str = ""
    id_kind: str = "identifier"
    settings_class: str | None = None

    def socket(self, name: str, direction: str | None = None) -> SocketDef | None:
        return next((item for item in self.sockets if item.name == name and (direction is None or item.direction == direction)), None)


def _fmt(version: tuple[int, int] | None) -> str:
    return "unknown" if version is None else f"{version[0]}.{version[1]}"


def describe_untranslated(node_type: str) -> str | None:
    """Reason text for a registered Blender node that has no lifter."""
    node = get_source_node("blender", node_type)
    if node is None:
        return None
    if node.span.status == "experimental":
        return f"{node.name} is unreleased and expected in Blender {_fmt(node.span.expected)}. NodeBridge does not translate it yet."
    if node.span.introduced is not None:
        return f"{node.name} was added in Blender {_fmt(node.span.introduced)}. NodeBridge does not translate it yet."
    return f"{node.name} is in the Blender node registry. NodeBridge does not translate it yet."


def _s(name: str, direction: str, data_type: str, **kwargs) -> SocketDef:
    if "since" in kwargs:
        kwargs["since"] = _pair(kwargs["since"])
    if "expected" in kwargs:
        kwargs["expected"] = _pair(kwargs["expected"])
    return SocketDef(name, direction, data_type, **kwargs)


def _i(name: str, data_type: str, **kwargs) -> SocketDef:
    return _s(name, "input", data_type, **kwargs)


def _o(name: str, data_type: str, **kwargs) -> SocketDef:
    return _s(name, "output", data_type, **kwargs)


def _menu(socket: str, token: str, label: str, since: tuple[int, int] | None = None) -> MenuChoice:
    return MenuChoice(socket, token, label, _pair(since) if since else None)


def _tree(tree: str, since: tuple[int, int] | None = None) -> TreeUse:
    return TreeUse(tree, _pair(since) if since else None)


def _span(introduced: tuple[int, int] | None = None, *, status: str = "released", expected: tuple[int, int] | None = None) -> VersionSpan:
    return VersionSpan(_pair(introduced) if introduced else None, None, status, _pair(expected) if expected else None)


def _node(node_id: str, name: str, **kwargs) -> SourceNode:
    kwargs.setdefault("dcc", "blender")
    return SourceNode(id=node_id, name=name, **kwargs)


def _b53(path: str) -> str:
    return _B53 + path


def _main(path: str) -> str:
    return _MAIN + path


_GEO = "source/blender/nodes/geometry/nodes/"
_FN = "source/blender/nodes/function/nodes/"
_SH = "source/blender/nodes/shader/nodes/"


def _blender_nodes() -> list[SourceNode]:
    introduced = _span(V53)
    geo = (_tree("geometry", V53),)
    shader = (_tree("shader", V53),)
    nodes: list[SourceNode] = []

    def add(item: SourceNode) -> None:
        nodes.append(item)

    add(_node(
        "GeometryNodeCombineList", "Combine List", category="geometry", span=introduced, trees=geo, coverage="partial",
        sockets=(_o("List", "dynamic", structure="list"),),
        sources=(GN53, _b53(_GEO + "node_geo_combine_list.cc")),
        notes="Inputs are a variable number of sockets of the list data type, plus an extend socket. The release notes call this Combine List.",
    ))
    add(_node(
        "GeometryNodeConstructCurves", "Construct Curves", category="geometry", span=introduced, trees=geo,
        sockets=(
            _o("Curves", "geometry"),
            _i("Positions", "vector", structure="list"),
            _i("Curve Offsets", "int", structure="list"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_construct_curves.cc")),
    ))
    add(_node(
        "GeometryNodeGeometryMaterials", "Geometry Materials", category="geometry", span=introduced, trees=geo,
        sockets=(
            _i("Geometry", "geometry"),
            _i("Component Type", "menu"),
            _o("Materials", "material", structure="list"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_geometry_materials.cc")),
        notes="Component Type keeps Mesh, Point Cloud, Curve, and Grease Pencil items from rna_enum_geometry_component_type_items. The item tokens are not copied here.",
    ))
    add(_node(
        "GeometryNodeGetGridNames", "Get Grid Names", category="geometry", span=introduced, trees=geo,
        sockets=(_i("Volume", "geometry"), _o("Names", "string", structure="list")),
        sources=(GN53, _b53(_GEO + "node_geo_get_grid_names.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilColor", "Grease Pencil Color", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Point", "color", structure="field"), _o("Fill", "color", structure="field")),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_color.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilDrawTime", "Grease Pencil Draw Time", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Creation Time", "float", structure="field"), _o("Delta Time", "float", structure="field")),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_draw_time.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilFillID", "Grease Pencil Fill ID", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Fill ID", "int", structure="field"),),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_fill_id.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilOpacity", "Grease Pencil Opacity", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Point", "float", structure="field"), _o("Fill", "float", structure="field")),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_opacity.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilStrokeSoftness", "Grease Pencil Stroke Softness", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Softness", "float", structure="field"),),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_stroke_softness.cc")),
    ))
    add(_node(
        "GeometryNodeGreasePencilStrokeVisibility", "Grease Pencil Stroke Visibility", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Is Hidden", "bool", structure="field"),),
        sources=(GN53, _b53(_GEO + "node_geo_grease_pencil_stroke_visibility.cc")),
    ))
    add(_node(
        "GeometryNodeGridDeactivateVoxels", "Deactivate Voxels", category="geometry", span=introduced, trees=geo,
        sockets=(
            _i("Grid", "dynamic", structure="grid"),
            _o("Grid", "dynamic", structure="grid"),
            _i("Selection", "bool", structure="field"),
            _i("Set Background Value", "bool", status="experimental", expected=V54),
        ),
        sources=(GN53, GN54, _b53(_GEO + "node_geo_grid_deactivate_voxels.cc"), _main(_GEO + "node_geo_grid_deactivate_voxels.cc")),
        notes="The node shipped in 5.3. Set Background Value is on main and is named in the 5.4 geometry notes. 5.4 is still alpha.",
    ))
    add(_node(
        "GeometryNodeGridSolvePoisson", "Grid Solve Poisson", category="geometry", span=introduced, trees=geo,
        sockets=(
            _o("Solution", "float", structure="grid"),
            _o("Success", "bool"),
            _o("Iterations", "int"),
            _o("Absolute Error", "float"),
            _o("Relative Error", "float"),
            _i("Grid", "float", structure="grid"),
            _i("Max Iterations", "int"),
            _i("Error Threshold", "float"),
            _i("Threshold Mode", "menu"),
            _i("Boundary", "menu"),
            _i("Boundary Value", "float", structure="field"),
            _i("Boundary Gradient", "vector", structure="field"),
            _i("Boundary Factor", "float", structure="field"),
            _o("Debug Boundary Value", "float", structure="grid"),
            _o("Debug Boundary Gradient", "vector", structure="grid"),
            _o("Debug Boundary Factor", "float", structure="grid"),
        ),
        menus=(
            _menu("Threshold Mode", "RELATIVE", "Relative"),
            _menu("Threshold Mode", "ABSOLUTE", "Absolute"),
            _menu("Boundary", "FIXED", "Fixed"),
            _menu("Boundary", "GRADIENT", "Gradient"),
            _menu("Boundary", "MIXED", "Mixed"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_grid_solve_poisson.cc")),
        notes="The 5.3 geometry notes call this node Poisson Solver. The node ui_name is Grid Solve Poisson.",
    ))
    add(_node(
        "GeometryNodeGridTopologyBoolean", "Grid Topology Boolean", category="geometry", span=introduced, trees=geo,
        sockets=(
            _i("Operation", "menu"),
            _i("Grid 1", "dynamic", structure="grid"),
            _o("Grid", "dynamic", structure="grid"),
            _i("Grid 2", "dynamic", structure="grid"),
        ),
        menus=(
            _menu("Operation", "INTERSECT", "Intersect"),
            _menu("Operation", "UNION", "Union"),
            _menu("Operation", "DIFFERENCE", "Difference"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_grid_topology_boolean.cc")),
    ))
    add(_node(
        "GeometryNodeImportSPZ", "Import SPZ", category="geometry", span=introduced, trees=geo,
        sockets=(_i("Path", "string"), _o("Points", "geometry")),
        sources=(RENDER53, _b53(_GEO + "node_geo_import_spz.cc")),
    ))
    add(_node(
        "GeometryNodeNURBSOrder", "NURBS Order", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Order", "int", structure="field"),),
        sources=(GN53, _b53(_GEO + "node_geo_nurbs_order.cc")),
        notes="The 5.3 notes describe new NURBS input nodes matching Set NURBS Order and Set NURBS Weight. This is the order input.",
    ))
    add(_node(
        "GeometryNodeNURBSWeight", "NURBS Weight", category="geometry", span=introduced, trees=geo,
        sockets=(_o("Weight", "float", structure="field"),),
        sources=(GN53, _b53(_GEO + "node_geo_nurbs_weight.cc")),
    ))
    add(_node(
        "GeometryNodeRasterizePoints", "Rasterize Points", category="geometry", span=introduced, trees=geo, coverage="partial",
        sockets=(
            _i("Points", "geometry"),
            _i("Grid Transform Mode", "menu"),
            _i("Voxel Size", "float"),
            _i("Matrix", "matrix"),
            _i("Kernel Type", "menu"),
            _i("Position", "vector", structure="field"),
        ),
        menus=(
            _menu("Grid Transform Mode", "VOXEL_SIZE", "Voxel Size"),
            _menu("Grid Transform Mode", "MATRIX", "Matrix"),
            _menu("Kernel Type", "CONSTANT", "Constant"),
            _menu("Kernel Type", "LINEAR", "Linear"),
            _menu("Kernel Type", "QUADRATIC", "Quadratic B-Spline"),
            _menu("Kernel Type", "CONSTANT", "Cubic B-Spline"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_rasterize_points.cc")),
        notes="Further inputs and grid outputs are created from the extend socket. In the 5.3 kernel enum the Cubic B-Spline item uses the token CONSTANT, the same token as Constant.",
    ))
    add(_node(
        "GeometryNodePointsSetType", "Set Point Cloud Type", category="geometry", span=introduced, trees=geo,
        sockets=(_i("Points", "geometry"), _o("Points", "geometry"), _i("Type", "menu")),
        sources=(RENDER53, _b53(_GEO + "node_geo_set_points_type.cc")),
        notes="Type uses rna_enum_pointcloud_type_items. The 5.3 rendering notes name the point-cloud types Points and 3D Gaussian Splats. Those enum tokens are not in the node file, so they are not stored as menu tokens.",
    ))
    add(_node(
        "FunctionNodeGetVectorComponent", "Get Vector Component", category="geometry", span=introduced,
        trees=(_tree("geometry", V53), _tree("shader", V53), _tree("compositor", V53)),
        sockets=(_i("Vector", "vector"), _i("Index", "int"), _o("Value", "float")),
        sources=(GN53, _b53(_FN + "node_fn_get_vector_component.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="The geometry notes say this node is also supported in shader and compositor nodes. The 5.3 shader add menu lists FunctionNodeGetVectorComponent. The 5.2 function CMake list does not contain this file.",
    ))

    # Changes to nodes that already existed.
    add(_node(
        "GeometryNodeCurveToMesh", "Curve to Mesh", category="geometry", trees=(_tree("geometry"),),
        sockets=(
            _o("Mesh", "geometry"),
            _i("Curve", "geometry"),
            _i("Profile Curve", "geometry"),
            _i("Scale", "float"),
            _i("Fill Caps", "bool"),
            _i("Miter Scale", "bool", since=V53),
            _i("Miter Scale Limit", "float", since=V53),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_curve_to_mesh.cc")),
        notes="Miter Scale is a boolean in the 5.3 declare. Miter Scale Limit is a float. Both are absent from the 5.2 file.",
    ))
    add(_node(
        "GeometryNodeRealizeInstances", "Realize Instances", category="geometry", trees=(_tree("geometry"),),
        sockets=(
            _i("Geometry", "geometry"),
            _o("Geometry", "geometry"),
            _i("Selection", "bool"),
            _i("Realize All", "bool"),
            _i("Depth", "int"),
            _i("Preserve Normals", "bool", since=V53),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_realize_instances.cc")),
        notes="Preserve Normals is the 5.3 addition. The other sockets were already in the 5.2 declare.",
    ))
    add(_node(
        "GeometryNodeImportPLY", "Import PLY", category="geometry", trees=(_tree("geometry"),), coverage="changes",
        sockets=(
            _i("Path", "string"),
            _o("Geometry", "geometry", identifier="Mesh", since=V53, previous_name="Mesh"),
        ),
        sources=(RENDER53, _b53(_GEO + "node_geo_import_ply.cc")),
        notes="The 5.3 declare renames the output to Geometry and keeps the identifier Mesh. Gaussian splat files can output a point cloud. The 5.2 output name was Mesh.",
    ))
    add(_node(
        "GeometryNodeSampleGrid", "Sample Grid", category="geometry", trees=(_tree("geometry"),),
        sockets=(
            _i("Grid", "dynamic", structure="grid"),
            _i("Position", "vector", structure="dynamic"),
            _i("Interpolation", "menu"),
            _o("Value", "dynamic"),
        ),
        menus=(
            _menu("Interpolation", "NEAREST", "Nearest Neighbor"),
            _menu("Interpolation", "TRILINEAR", "Trilinear"),
            _menu("Interpolation", "TRIQUADRATIC", "Triquadratic"),
            _menu("Interpolation", "TRICUBIC", "Tricubic", since=V53),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_sample_grid.cc")),
        notes="TRICUBIC is new in the 5.3 enum. NEAREST, TRILINEAR, and TRIQUADRATIC are already in the 5.2 file. The notes describe improved quadratic and cubic sampling.",
    ))
    add(_node(
        "GeometryNodeBoneInfo", "Bone Info", category="geometry", trees=(_tree("geometry"), _tree("compositor")),
        sockets=(
            _o("Pose", "matrix"),
            _o("Local Pose", "matrix"),
            _o("Transform Pose", "matrix"),
            _o("Rest Pose", "matrix"),
            _o("Rest Length", "float"),
            _o("Exists", "bool"),
            _o("Envelope Distance", "float", since=V53),
            _o("Radius Head", "float", since=V53),
            _o("Radius Tail", "float", since=V53),
            _i("Armature", "object"),
            _i("Bone Name", "string"),
        ),
        sources=(GN53, _b53(_GEO + "node_geo_bone_info.cc")),
        notes="Envelope Distance, Radius Head, and Radius Tail are the 5.3 envelope outputs. They are absent from blender-v5.2-release. The 5.3 file has no Parent Name output. Parent Name is present on main and is not in the 5.3 release or the 5.4 geometry notes, so it is not registered.",
    ))
    add(_node(
        "ShaderNodeBsdfPrincipled", "Principled BSDF", category="shader", trees=(_tree("shader"),), coverage="changes",
        sockets=(
            _i("Transmission Dispersion Scale", "float", since=V53),
            _i("Transmission Dispersion Abbe Number", "float", since=V53),
        ),
        sources=(CYCLES53, _b53(_SH + "node_shader_bsdf_principled.cc")),
        notes="These two inputs are the only declare additions between the 5.2 and 5.3 Principled BSDF files. The node description says the shader is based on the OpenPBR model. The MaterialX export in that file writes open_pbr_surface and does not connect these two sockets.",
    ))
    add(_node(
        "ShaderNodeBsdfGlass", "Glass BSDF", category="shader", trees=(_tree("shader"),), coverage="changes",
        sockets=(
            _i("Anisotropy", "float", since=V53),
            _i("Rotation", "float", since=V53),
            _i("Tangent", "vector", since=V53),
        ),
        sources=(CYCLES53, _b53(_SH + "node_shader_bsdf_glass.cc")),
        notes="The 5.3 cycles notes add roughness anisotropy to Glass BSDF. The 5.3 declare adds Anisotropy, Rotation, and Tangent, which are absent from the 5.2 file.",
    ))

    # Shader editor gained these nodes in 5.3. Several already existed in Geometry Nodes.
    add(_node(
        "GeometryNodeIndexSwitch", "Index Switch", category="shader", span=_span(), trees=(_tree("geometry"), _tree("shader", V53)), coverage="partial",
        sockets=(_i("Index", "int"), _o("Output", "dynamic")),
        sources=(RENDER53, _b53(_GEO + "node_geo_index_switch.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="Item inputs are dynamic. The 5.3 rendering notes add Index Switch to shader nodes. The shader add menu lists it. It was already a geometry node.",
    ))
    add(_node(
        "GeometryNodeSwitch", "Switch", category="shader", trees=(_tree("geometry"), _tree("shader", V53)), coverage="availability",
        sources=(RENDER53, _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="The 5.3 shader add menu lists GeometryNodeSwitch. The 5.2 shader menu does not. Socket names are unchanged from the geometry node.",
    ))
    add(_node(
        "FunctionNodeBooleanMath", "Boolean Math", category="shader", trees=(_tree("geometry"), _tree("shader", V53)), coverage="availability",
        sockets=(
            _i("Boolean", "bool", identifier="Boolean"),
            _i("Boolean", "bool", identifier="Boolean_001"),
            _o("Boolean", "bool"),
        ),
        sources=(RENDER53, _b53(_FN + "node_fn_boolean_math.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="The second Boolean input is omitted when the operation is NOT. The 5.3 shader menu adds this node.",
    ))
    add(_node(
        "FunctionNodeIntegerMath", "Integer Math", category="shader", trees=(_tree("geometry"), _tree("shader", V53)),
        sockets=(
            _i("Value", "int", identifier="Value"),
            _i("Value", "int", identifier="Value_001"),
            _i("Value", "int", identifier="Value_002"),
            _o("Value", "int"),
        ),
        sources=(RENDER53, _b53(_FN + "node_fn_integer_math.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="Labels depend on the operation. Identifiers stay Value, Value_001, and Value_002. Added to the shader menu in 5.3.",
    ))
    add(_node(
        "GeometryNodeWarning", "Warning", category="shader", trees=(_tree("geometry"), _tree("shader", V53)),
        sockets=(_i("Show", "bool"), _o("Show", "bool"), _i("Message", "string")),
        sources=(RENDER53, _b53(_GEO + "node_geo_warning.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
    ))
    add(_node(
        "NodeEnableOutput", "Enable Output", category="shader", trees=(_tree("geometry"), _tree("shader", V53)),
        sockets=(
            _i("Enable", "bool", structure="single"),
            _i("Value", "dynamic", structure="dynamic"),
            _o("Value", "dynamic"),
        ),
        sources=(RENDER53, _b53(_GEO + "node_geo_enable_output.cc"), _b53("scripts/startup/bl_ui/node_add_menu_shader.py")),
    ))

    string_sources = (RENDER53, _b53("scripts/startup/bl_ui/node_add_menu_shader.py"))
    add(_node("FunctionNodeInputSpecialCharacters", "Special Characters", category="shader", trees=shader, sockets=(_o("Line Break", "string"), _o("Tab", "string")), sources=string_sources + (_b53(_FN + "node_fn_input_special_characters.cc"),), notes="Listed in the 5.3 shader add menu and absent from the 5.2 shader menu. The rendering notes group these as String Nodes."))
    add(_node("FunctionNodeStringLength", "String Length", category="shader", trees=shader, sockets=(_i("String", "string"), _o("Length", "int")), sources=string_sources + (_b53(_FN + "node_fn_string_length.cc"),)))
    add(_node(
        "FunctionNodeFindInString", "Find in String", category="shader", trees=shader,
        sockets=(_i("String", "string"), _i("Search", "string"), _i("Mode", "menu"), _o("First Found", "int"), _o("Count", "int")),
        menus=(_menu("Mode", "FROM_START", "From Start"), _menu("Mode", "FROM_END", "From End")),
        sources=string_sources + (_b53(_FN + "node_fn_find_in_string.cc"),),
    ))
    add(_node(
        "FunctionNodeValueToString", "Value to String", category="shader", trees=shader, coverage="partial",
        sockets=(_i("Value", "dynamic"), _i("Decimals", "int"), _i("Base", "int"), _i("Padding", "int"), _o("String", "string")),
        sources=string_sources + (_b53(_FN + "node_fn_value_to_string.cc"),),
        notes="The node property data_type is FLOAT (Float) or INT (Integer). It is not a socket.",
    ))
    add(_node(
        "FunctionNodeFormatString", "Format String", category="shader", trees=shader, coverage="partial",
        sockets=(_i("Format", "string"), _o("String", "string")),
        sources=string_sources + (_b53(_FN + "node_fn_format_string.cc"),),
        notes="Further inputs are created for format fields. Only the fixed Format input and String output are registered.",
    ))
    add(_node("FunctionNodeReplaceString", "Replace String", category="shader", trees=shader, sockets=(_i("String", "string"), _o("String", "string"), _i("Find", "string"), _i("Replace", "string")), sources=string_sources + (_b53(_FN + "node_fn_replace_string.cc"),)))
    add(_node(
        "FunctionNodeStringToValue", "String to Value", category="shader", trees=shader, coverage="partial",
        sockets=(_i("String", "string"), _i("Base", "int"), _o("Value", "dynamic"), _o("Length", "int")),
        sources=string_sources + (_b53(_FN + "node_fn_string_to_value.cc"),),
        notes="The node property data_type is FLOAT (Float) or INT (Integer). It is not a socket.",
    ))
    add(_node("FunctionNodeSliceString", "Slice String", category="shader", trees=shader, sockets=(_i("String", "string"), _o("String", "string"), _i("Position", "int"), _i("Length", "int")), sources=string_sources + (_b53(_FN + "node_fn_slice_string.cc"),)))
    add(_node("FunctionNodeReverseString", "Reverse String", category="shader", trees=shader, sockets=(_i("String", "string"), _o("String", "string")), sources=string_sources + (_b53(_FN + "node_fn_reverse_string.cc"),)))
    add(_node(
        "FunctionNodeSetStringCase", "Set String Case", category="shader", trees=shader,
        sockets=(_i("String", "string"), _o("String", "string"), _i("Case", "menu")),
        menus=(_menu("Case", "UPPERCASE", "Uppercase"), _menu("Case", "LOWERCASE", "Lowercase")),
        sources=string_sources + (_b53(_FN + "node_fn_set_string_case.cc"),),
    ))
    add(_node("FunctionNodeTrimString", "Trim String", category="shader", trees=shader, sockets=(_i("String", "string"), _o("String", "string"), _i("Characters", "string"), _i("Whitespace", "bool"), _i("Start", "bool"), _i("End", "bool")), sources=string_sources + (_b53(_FN + "node_fn_trim_string.cc"),)))
    add(_node(
        "FunctionNodeInputString", "String", category="shader", trees=shader, coverage="availability",
        sockets=(_o("String", "string"),),
        sources=string_sources + (_b53(_FN + "node_fn_input_string.cc"),),
        notes="Added to the shader constant menu in 5.3. Geometry Nodes already used this node.",
    ))
    add(_node(
        "FunctionNodeMatchString", "Match String", category="shader", trees=shader,
        sockets=(_i("String", "string"), _i("Operation", "menu"), _i("Key", "string"), _o("Result", "bool")),
        menus=(
            _menu("Operation", "STARTS_WITH", "Starts With"),
            _menu("Operation", "ENDS_WITH", "Ends With"),
            _menu("Operation", "CONTAINS", "Contains"),
        ),
        sources=string_sources + (_b53(_FN + "node_fn_match_string.cc"),),
    ))

    add(_node(
        "ShaderNodeLightAccumulation", "Light Accumulation", category="shader", span=introduced, trees=shader,
        sockets=(
            _i("Diffuse Light", "color"), _i("Diffuse Color", "color"),
            _i("Glossy Light", "color"), _i("Glossy Color", "color"),
            _i("Transmission Light", "color"), _i("Transmission Color", "color"),
            _i("Weight", "float"), _i("LightIndex", "int"), _o("Shader", "shader"),
        ),
        sources=(EEVEE53, _b53(_SH + "node_shader_light_accumulation.cc")),
    ))
    add(_node(
        "ShaderNodeLightInfo", "Light Info", category="shader", span=introduced, trees=shader,
        sockets=(_i("LightIndex", "int"), _o("Color", "color"), _o("Power", "float"), _o("Position", "vector")),
        sources=(EEVEE53, _b53(_SH + "node_shader_light_info.cc")),
    ))
    add(_node(
        "ShaderNodeLightEvaluation", "Light Evaluation", category="shader", span=introduced, trees=shader,
        sockets=(
            _i("Position", "vector"), _i("Normal", "vector"), _i("Roughness", "float"), _i("LightIndex", "int"),
            _o("Factor", "float"), _o("Mask", "float"), _o("Direction", "vector"), _o("Distance", "float"),
        ),
        sources=(EEVEE53, _b53(_SH + "node_shader_light_evaluation.cc")),
    ))
    add(_node(
        "ShaderNodeShadowRaycast", "Shadow Raycast", category="shader", span=introduced, trees=shader,
        sockets=(_i("Position", "vector"), _i("Softness", "float"), _i("LightIndex", "int"), _o("Color", "color")),
        sources=(EEVEE53, _b53(_SH + "node_shader_shadow_raycast.cc")),
        notes="The EEVEE notes describe a shadow mask. The 5.3 declare output is a color socket named Color.",
    ))

    # 5.4 alpha, on main. Not a release.
    experimental = _span(status="experimental", expected=V54)
    add(_node(
        "GeometryNodeGetBoneNames", "Get Bone Names", category="geometry", span=experimental, trees=(_tree("geometry"),),
        sockets=(_o("Names", "string", structure="list"), _i("Armature", "object")),
        sources=(GN54, GET_BONES, _main(_GEO + "node_geo_get_bone_names.cc")),
        notes="Commit 45528f6905 landed on main on 2026-12-03. The 5.4 geometry notes list it. The 5.4 release notes say 5.4 is alpha, developed on main, until 2027-02-03. The node is not in blender-v5.3-release.",
    ))
    add(_node(
        "GeometryNodeDelaunayTriangulation", "Delaunay Triangulation", category="geometry", span=experimental, trees=(_tree("geometry"),),
        sockets=(
            _i("Geometry", "geometry"), _i("Group ID", "int"), _i("Mode", "menu"), _i("Type", "menu"), _i("Fill Rule", "menu"),
            _o("Mesh", "geometry"), _o("Intersection Points", "bool", structure="field"),
        ),
        menus=(
            _menu("Mode", "FULL", "Full"),
            _menu("Mode", "INSIDE", "Inside"),
            _menu("Mode", "INSIDE_WITH_HOLES", "Inside With Holes"),
            _menu("Type", "TRIANGLES", "Triangles"),
            _menu("Type", "NGONS", "N-gons"),
            _menu("Fill Rule", "EVEN_ODD", "Even-Odd"),
            _menu("Fill Rule", "NON_ZERO", "Non-Zero"),
        ),
        sources=(GN54, REL54, _main(_GEO + "node_geo_delaunay_triangulation.cc")),
        notes="Named in the 5.4 geometry notes. 5.4 is alpha. Intersection Points is a boolean field output in that file.",
    ))
    add(_node(
        "GeometryNodeGreasePencilMaterialInfo", "Grease Pencil Material Info", category="geometry", span=experimental, trees=(_tree("geometry"),),
        sockets=(
            _o("Stroke Base Color", "color"), _o("Stroke Holdout", "bool"), _o("Stroke Self Overlap", "bool"),
            _o("Fill Base Color", "color"), _o("Fill Holdout", "bool"), _i("Material", "material"),
        ),
        sources=(REL54, _main(_GEO + "node_geo_grease_pencil_material_info.cc")),
        notes="The file is on main and is not in the 5.3 geometry CMake list. The 5.4 geometry notes page does not name this node. It is marked expected in 5.4 because that is the version under development on main.",
    ))
    add(_node(
        "ShaderNodeBsdfOpenPBR", "OpenPBR BSDF", category="shader", span=experimental, trees=(_tree("shader"),),
        sockets=(
            _i("Weight", "float", availability="gpu_internal"),
            *(_i(label, data_type) for label, _port, data_type in OPENPBR_BSDF_PORTS),
            _o("BSDF", "shader"),
        ),
        sources=(REL54, _main(_SH + "node_shader_bsdf_open_pbr.cc"), _main("scripts/startup/bl_ui/node_add_menu_shader.py")),
        notes="On main, and in the main shader add menu, not in the 5.3 shader menu. The 5.4 cycles notes page does not list it. Expected in 5.4 because 5.4 is developed on main. Weight is declared available only for GPU-internal trees. Socket labels match the OpenPBR Surface ports except Weight, which has no MaterialX port.",
    ))
    return nodes


def _other_nodes() -> list[SourceNode]:
    ports = tuple(_s(name, direction, data_type) for name, data_type, direction in MATERIALX_OPENPBR_PORTS)
    return [
        _node(
            "open_pbr_surface",
            "OpenPBR Surface",
            dcc="materialx",
            category="material",
            span=_span(MATERIALX_OPENPBR_SINCE),
            sockets=ports,
            sources=(MTLX_SPEC, MTLX_LOG),
            notes="MaterialX 1.39.0 added OpenPBR Surface. The ports are the 1.1.2 interface in the MaterialX PBR specification. OpenUSD materials use this MaterialX node. There is no separate OpenUSD socket list beyond that.",
        ),
        _node(
            "mtlxopen_pbr_surface",
            "MtlX OpenPBR Surface",
            dcc="houdini",
            category="material",
            span=_span((21, 0)),
            sockets=tuple(_s(name, direction, data_type) for name, data_type, direction in MATERIALX_OPENPBR_PORTS),
            sources=(HOU_OPBR, MTLX_SPEC),
            notes="SideFX documents the VOP mtlxopen_pbr_surface since Houdini 21.0. Parameter names follow the MaterialX ports.",
        ),
        SourceNode(
            id="Concave Hull",
            name="Concave Hull",
            dcc="unreal",
            category="pcg",
            span=_span(status="experimental", expected=(5, 9)),
            coverage="availability",
            sources=(UE59,),
            notes="The Unreal Engine 5.9 preview notes (updated 2026-11-19) say the Procedural Content Generation framework adds a Concave Hull node. They do not give a settings class, pins, or properties. The page titled Unreal Engine 5.9 Release Notes currently serves the 5.8 release notes, so a final 5.9 node list was not available. No renamed PCG node is named in the preview notes.",
            id_kind="display_name",
            settings_class=None,
        ),
    ]


def _build() -> dict[tuple[str, str], SourceNode]:
    found: dict[tuple[str, str], SourceNode] = {}
    for item in _blender_nodes() + _other_nodes():
        key = (item.dcc, item.id)
        if key in found:
            raise ValueError(f"duplicate source node {key}")
        found[key] = item
    return found


_CATALOG = _build()


def source_nodes() -> list[SourceNode]:
    return list(_CATALOG.values())


def get_source_node(dcc: str, node_id: str) -> SourceNode | None:
    return _CATALOG.get((dcc, node_id))


def released_nodes(dcc: str, version: tuple[int, ...], *, category: str | None = None) -> list[SourceNode]:
    return [
        node
        for node in _CATALOG.values()
        if node.dcc == dcc and node.span.released_in(version) and (category is None or node.category == category)
    ]


def _node_dict(node: SourceNode) -> dict:
    data = asdict(node)
    data["span"] = asdict(node.span)
    return data


def catalog_dict() -> list[dict]:
    return [_node_dict(node) for node in source_nodes()]


def _span_from(data: dict) -> VersionSpan:
    return VersionSpan(
        _pair(tuple(data["introduced"]) if data.get("introduced") else None),
        _pair(tuple(data["until"]) if data.get("until") else None),
        data.get("status", "released"),
        _pair(tuple(data["expected"]) if data.get("expected") else None),
    )


def _socket_from(data: dict) -> SocketDef:
    return SocketDef(
        data["name"],
        data["direction"],
        data["data_type"],
        data.get("identifier"),
        data.get("structure"),
        _pair(tuple(data["since"]) if data.get("since") else None),
        data.get("status", "released"),
        _pair(tuple(data["expected"]) if data.get("expected") else None),
        data.get("previous_name"),
        data.get("availability"),
    )


def node_from_dict(data: dict) -> SourceNode:
    return SourceNode(
        id=data["id"],
        name=data["name"],
        dcc=data["dcc"],
        category=data["category"],
        span=_span_from(data.get("span") or {}),
        sockets=tuple(_socket_from(item) for item in data.get("sockets") or ()),
        menus=tuple(MenuChoice(item["socket"], item["token"], item["label"], _pair(tuple(item["since"]) if item.get("since") else None)) for item in data.get("menus") or ()),
        trees=tuple(TreeUse(item["tree"], _pair(tuple(item["since"]) if item.get("since") else None)) for item in data.get("trees") or ()),
        coverage=data.get("coverage", "declare"),
        sources=tuple(data.get("sources") or ()),
        notes=data.get("notes") or "",
        id_kind=data.get("id_kind", "identifier"),
        settings_class=data.get("settings_class"),
    )


def catalog_from_dict(data: list[dict]) -> list[SourceNode]:
    return [node_from_dict(item) for item in data]


def validate_catalog(nodes: list[SourceNode] | None = None) -> list[str]:
    """Structural problems in a catalog. An empty list means the entries are well formed."""
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    for node in nodes if nodes is not None else source_nodes():
        key = (node.dcc, node.id)
        if not node.id or not node.name:
            problems.append(f"{key} is missing an id or a name")
        if key in seen:
            problems.append(f"duplicate {key}")
        seen.add(key)
        if node.span.status not in ("released", "experimental"):
            problems.append(f"{key} has status {node.span.status}")
        if node.span.status == "experimental":
            if node.span.expected is None:
                problems.append(f"{key} is experimental without an expected version")
            if node.span.introduced is not None:
                problems.append(f"{key} is experimental and also has an introduced version")
        elif node.span.expected is not None:
            problems.append(f"{key} is released and also has an expected version")
        if node.span.introduced and node.span.until and node.span.until <= node.span.introduced:
            problems.append(f"{key} ends at or before it starts")
        if node.coverage not in ("declare", "changes", "availability", "partial"):
            problems.append(f"{key} has coverage {node.coverage}")
        if not node.sources:
            problems.append(f"{key} has no source")
        if node.id_kind == "display_name" and node.settings_class:
            problems.append(f"{key} uses a display name and also a settings class")
        identifiers: set[tuple[str, str]] = set()
        for socket in node.sockets:
            if not socket.name or socket.direction not in ("input", "output") or not socket.data_type:
                problems.append(f"{key} has a socket without a name, direction, or type")
            if socket.status not in ("released", "experimental"):
                problems.append(f"{key} socket {socket.name} has status {socket.status}")
            if socket.status == "experimental" and socket.expected is None:
                problems.append(f"{key} socket {socket.name} is experimental without an expected version")
            ident = socket.identifier or socket.name
            marker = (socket.direction, ident)
            if marker in identifiers:
                problems.append(f"{key} repeats {socket.direction} {ident}")
            identifiers.add(marker)
        socket_names = {item.name for item in node.sockets}
        for choice in node.menus:
            if choice.socket not in socket_names:
                problems.append(f"{key} menu {choice.token} is on unknown socket {choice.socket}")
            if not choice.token or not choice.label:
                problems.append(f"{key} has an empty menu token or label")
    return problems
