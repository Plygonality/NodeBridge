"""Source-node registry: version spans, sockets, and OpenPBR mapping."""

from helpers import TreeBuilder, compile_example, socket

from nodebridge.compiler.diagnostics import DiagnosticBag
from nodebridge.compiler.pipeline import CompileOptions, compile_document
from nodebridge.frontend.blender.frontend import BlenderFrontend
from nodebridge.ir.graph import TreeKind
from nodebridge.ir.types import DataType
from nodebridge.registry.openpbr import MATERIALX_OPENPBR_PORTS, PRINCIPLED_TO_OPENPBR, open_pbr_for
from nodebridge.registry.source_nodes import (
    catalog_dict,
    catalog_from_dict,
    get_source_node,
    released_nodes,
    source_nodes,
    validate_catalog,
)

G = DataType.GEOMETRY
F = DataType.FLOAT
S = DataType.SHADER
COL = DataType.COLOR


def test_catalog_validates_and_round_trips():
    problems = validate_catalog()
    assert problems == []
    again = catalog_from_dict(catalog_dict())
    assert validate_catalog(again) == []
    assert [(node.dcc, node.id) for node in again] == [(node.dcc, node.id) for node in source_nodes()]
    for original, loaded in zip(source_nodes(), again, strict=True):
        assert loaded == original


def test_blender_53_nodes_are_released_and_52_excludes_new_ones():
    construct = get_source_node("blender", "GeometryNodeConstructCurves")
    assert construct is not None
    assert construct.span.released_in((5, 3))
    assert not construct.span.released_in((5, 2))
    assert construct.socket("Positions").structure == "list"
    assert construct.socket("Curve Offsets").data_type == "int"
    assert "GeometryNodeImportSPZ" in {node.id for node in released_nodes("blender", (5, 3), category="geometry")}
    assert "GeometryNodeImportSPZ" not in {node.id for node in released_nodes("blender", (5, 2), category="geometry")}
    sample = get_source_node("blender", "GeometryNodeSampleGrid")
    tricubic = next(item for item in sample.menus if item.token == "TRICUBIC")
    assert tricubic.present_in((5, 3)) and not tricubic.present_in((5, 2))
    ply = get_source_node("blender", "GeometryNodeImportPLY").socket("Geometry", "output")
    assert ply.identifier == "Mesh" and ply.previous_name == "Mesh" and ply.present_in((5, 3))
    assert not ply.present_in((5, 2))


def test_bone_info_envelope_is_in_53_and_parent_name_is_not_registered():
    bone = get_source_node("blender", "GeometryNodeBoneInfo")
    assert bone.socket("Envelope Distance").present_in((5, 3))
    assert not bone.socket("Envelope Distance").present_in((5, 2))
    assert bone.socket("Pose").present_in((5, 2))
    assert bone.socket("Parent Name") is None
    assert all(item.name != "Parent Name" for item in bone.sockets)


def test_get_bone_names_is_experimental_for_5_4():
    node = get_source_node("blender", "GeometryNodeGetBoneNames")
    assert node.span.status == "experimental"
    assert node.span.expected_in((5, 4))
    assert not node.span.released_in((5, 4))
    assert not node.span.released_in((5, 3))
    assert node.socket("Names").structure == "list"
    assert node.socket("Armature").data_type == "object"
    builder = TreeBuilder("Bones")
    builder.interface("Socket_0", "Geometry", "INPUT", G).interface("Socket_1", "Geometry", "OUTPUT", G).interface("Socket_2", "Names", "OUTPUT", DataType.STRING).group_io()
    builder.node(
        "Names",
        "GeometryNodeGetBoneNames",
        inputs=[socket("Armature", DataType.OBJECT)],
        outputs=[socket("Names", DataType.STRING, output=True)],
    )
    builder.link("Group Input", "Socket_0", "Group Output", "Socket_1").link("Names", "Names", "Group Output", "Socket_2")
    bag = DiagnosticBag()
    graph = BlenderFrontend().lift(builder.document(), bag)
    op = next(item for item in graph.ops.values() if item.kind == "UNSUPPORTED_OPERATION")
    assert op.params["source_type"] == "GeometryNodeGetBoneNames"
    assert "unreleased" in op.params["reason"] and "5.4" in op.params["reason"]
    assert any(item.code == "lift.unsupported" for item in bag)


def test_principled_dispersion_lifts_and_houdini_21_writes_openpbr():
    builder = TreeBuilder("Open", TreeKind.SHADER)
    builder.node(
        "BSDF",
        "ShaderNodeBsdfPrincipled",
        inputs=[
            socket("Base Color", COL, [0.8, 0.8, 0.8, 1]),
            socket("Metallic", F, 1.0),
            socket("Roughness", F, 0.3),
            socket("Specular IOR Level", F, 0.5),
            socket("Transmission Dispersion Scale", F, 0.25),
            socket("Transmission Dispersion Abbe Number", F, 20.0),
        ],
        outputs=[socket("BSDF", S, output=True)],
    )
    builder.node("Out", "ShaderNodeOutputMaterial", inputs=[socket("Surface", S)], is_active_output=True)
    builder.link("BSDF", "BSDF", "Out", "Surface")
    document = builder.document(display_name="Open")
    graph = BlenderFrontend().lift(document, DiagnosticBag())
    bsdf = next(item for item in graph.ops.values() if item.kind == "SHADER_BSDF")
    assert bsdf.inputs["transmission_dispersion_scale"].value == 0.25
    assert bsdf.inputs["metallic"].value == 1.0
    older = compile_document(document, "houdini", CompileOptions(houdini_version=(20, 5)))
    assert "mtlxstandard_surface" in older.code.code
    assert "mtlxopen_pbr_surface" not in older.code.code
    newer = compile_document(document, "houdini", CompileOptions(houdini_version=(21, 0)))
    code = newer.code.code
    assert "mtlxopen_pbr_surface" in code
    assert 'nb_set(' in code and "base_metalness" in code
    assert "transmission_dispersion_scale" in code
    assert "transmission_dispersion_abbe_number" in code
    assert "specular_weight" in code


def test_openpbr_bsdf_node_maps_onto_materialx_ports():
    ports = {name for name, _type, direction in MATERIALX_OPENPBR_PORTS if direction == "input"}
    for _key, port, _data_type, _scale in PRINCIPLED_TO_OPENPBR:
        assert port in ports
    assert "weight" not in ports
    node = get_source_node("blender", "ShaderNodeBsdfOpenPBR")
    assert node.span.expected_in((5, 4))
    assert node.socket("Weight").availability == "gpu_internal"
    assert get_source_node("materialx", "open_pbr_surface").span.released_in((1, 39))
    assert not get_source_node("materialx", "open_pbr_surface").span.released_in((1, 38))
    assert get_source_node("houdini", "mtlxopen_pbr_surface").span.released_in((21, 0))
    assert not open_pbr_for("houdini", (20, 5))
    assert open_pbr_for("houdini", (21, 0))
    assert open_pbr_for("materialx", (1, 39))
    builder = TreeBuilder("PBR", TreeKind.SHADER)
    builder.node(
        "OpenPBR",
        "ShaderNodeBsdfOpenPBR",
        inputs=[socket("Base Color", COL, [0.2, 0.3, 0.4, 1]), socket("Base Metalness", F, 1.0)],
        outputs=[socket("BSDF", S, output=True)],
    )
    builder.node("Out", "ShaderNodeOutputMaterial", inputs=[socket("Surface", S)], is_active_output=True)
    builder.link("OpenPBR", "BSDF", "Out", "Surface")
    document = builder.document(display_name="PBR")
    houdini = compile_document(document, "houdini", CompileOptions(houdini_version=(21, 0)))
    assert "mtlxopen_pbr_surface" in houdini.code.code and "base_metalness" in houdini.code.code
    unreal = compile_document(document, "unreal")
    assert "MP_BASE_COLOR" in unreal.code.code and "MP_METALLIC" in unreal.code.code


def test_unreal_59_concave_hull_has_no_invented_class():
    node = get_source_node("unreal", "Concave Hull")
    assert node.id_kind == "display_name"
    assert node.settings_class is None
    assert node.sockets == ()
    assert node.span.expected_in((5, 9))
    assert not node.span.released_in((5, 9))
    assert "settings class" in node.notes


def test_default_houdini_scripts_stay_on_standard_surface():
    code = compile_example("shader", "houdini").code.code
    assert "mtlxstandard_surface" in code
    assert "mtlxopen_pbr_surface" not in code
