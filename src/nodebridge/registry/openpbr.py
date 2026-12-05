"""Principled BSDF to OpenPBR Surface mapping.

The pairs below are the ``open_pbr_surface`` inputs Blender 5.3 writes in
``node_shader_materialx`` for Principled BSDF (``blender-v5.3-release``,
``source/blender/nodes/shader/nodes/node_shader_bsdf_principled.cc``).
Scalar adjustments are the ones in that function:

* Specular IOR Level is multiplied by 2 before ``specular_weight``.
* Anisotropic is multiplied by 0.7 before ``specular_roughness_anisotropy``.
* Thin Film Thickness is multiplied by 0.001 (micrometres) and
  ``thin_film_weight`` is 1 when that thickness is greater than 0, else 0.
* ``transmission_color`` and ``subsurface_color`` reuse Base Color.
* ``base_weight`` is the constant 1.

The tangent rotation in that function (anisotropy rotated by
``-((rotation * 360) + 90)`` degrees) is not applied here. Blender's 5.3
export also does not connect the two Transmission Dispersion sockets.
Those sockets use the OpenPBR port names, so they are passed through.

MaterialX added ``open_pbr_surface`` in 1.39.0. The port list is the
OpenPBR Surface 1.1.2 interface in the MaterialX PBR specification.
Houdini's VOP is ``mtlxopen_pbr_surface``, documented since 21.0.
"""

from __future__ import annotations

from dataclasses import dataclass

# (semantic input, OpenPBR port, feed type, constant scale or None)
# feed type is the NodeBridge data type name used when setting a constant.
PrincipledBinding = tuple[str, str, str, float | None]

PRINCIPLED_TO_OPENPBR: tuple[PrincipledBinding, ...] = (
    ("base_color", "base_color", "color", None),
    ("diffuse_roughness", "base_diffuse_roughness", "float", None),
    ("metallic", "base_metalness", "float", None),
    ("roughness", "specular_roughness", "float", None),
    ("ior", "specular_ior", "float", None),
    ("specular", "specular_weight", "float", 2.0),
    ("specular_tint", "specular_color", "color", None),
    ("anisotropic", "specular_roughness_anisotropy", "float", 0.7),
    ("transmission", "transmission_weight", "float", None),
    ("transmission_dispersion_scale", "transmission_dispersion_scale", "float", None),
    ("transmission_dispersion_abbe_number", "transmission_dispersion_abbe_number", "float", None),
    ("subsurface", "subsurface_weight", "float", None),
    ("subsurface_scale", "subsurface_radius", "float", None),
    ("subsurface_radius", "subsurface_radius_scale", "color", None),
    ("subsurface_anisotropy", "subsurface_scatter_anisotropy", "float", None),
    ("sheen", "fuzz_weight", "float", None),
    ("sheen_tint", "fuzz_color", "color", None),
    ("sheen_roughness", "fuzz_roughness", "float", None),
    ("coat", "coat_weight", "float", None),
    ("coat_tint", "coat_color", "color", None),
    ("coat_roughness", "coat_roughness", "float", None),
    ("coat_ior", "coat_ior", "float", None),
    ("emission_strength", "emission_luminance", "float", None),
    ("emission_color", "emission_color", "color", None),
    ("thin_film_ior", "thin_film_ior", "float", None),
    ("normal", "geometry_normal", "vector", None),
    ("coat_normal", "geometry_coat_normal", "vector", None),
    ("tangent", "geometry_tangent", "vector", None),
    ("alpha", "geometry_opacity", "float", None),
    ("thin_wall", "geometry_thin_walled", "float", None),
)

# Blender OpenPBR BSDF socket label -> MaterialX port. Weight has no port.
OPENPBR_BSDF_PORTS: tuple[tuple[str, str, str], ...] = (
    ("Base Weight", "base_weight", "float"),
    ("Base Color", "base_color", "color"),
    ("Base Metalness", "base_metalness", "float"),
    ("Base Diffuse Roughness", "base_diffuse_roughness", "float"),
    ("Specular Weight", "specular_weight", "float"),
    ("Specular Color", "specular_color", "color"),
    ("Specular Roughness", "specular_roughness", "float"),
    ("Specular Roughness Anisotropy", "specular_roughness_anisotropy", "float"),
    ("Specular IOR", "specular_ior", "float"),
    ("Transmission Weight", "transmission_weight", "float"),
    ("Transmission Color", "transmission_color", "color"),
    ("Transmission Depth", "transmission_depth", "float"),
    ("Transmission Scatter", "transmission_scatter", "color"),
    ("Transmission Scatter Anisotropy", "transmission_scatter_anisotropy", "float"),
    ("Transmission Dispersion Scale", "transmission_dispersion_scale", "float"),
    ("Transmission Dispersion Abbe Number", "transmission_dispersion_abbe_number", "float"),
    ("Subsurface Weight", "subsurface_weight", "float"),
    ("Subsurface Color", "subsurface_color", "color"),
    ("Subsurface Radius", "subsurface_radius", "float"),
    ("Subsurface Radius Scale", "subsurface_radius_scale", "color"),
    ("Subsurface Scatter Anisotropy", "subsurface_scatter_anisotropy", "float"),
    ("Coat Weight", "coat_weight", "float"),
    ("Coat Color", "coat_color", "color"),
    ("Coat Roughness", "coat_roughness", "float"),
    ("Coat Roughness Anisotropy", "coat_roughness_anisotropy", "float"),
    ("Coat IOR", "coat_ior", "float"),
    ("Coat Darkening", "coat_darkening", "float"),
    ("Fuzz Weight", "fuzz_weight", "float"),
    ("Fuzz Color", "fuzz_color", "color"),
    ("Fuzz Roughness", "fuzz_roughness", "float"),
    ("Emission Luminance", "emission_luminance", "float"),
    ("Emission Color", "emission_color", "color"),
    ("Thin Film Weight", "thin_film_weight", "float"),
    ("Thin Film Thickness", "thin_film_thickness", "float"),
    ("Thin Film IOR", "thin_film_ior", "float"),
    ("Geometry Opacity", "geometry_opacity", "float"),
    ("Geometry Thin Walled", "geometry_thin_walled", "bool"),
    ("Geometry Normal", "geometry_normal", "vector"),
    ("Geometry Tangent", "geometry_tangent", "vector"),
    ("Geometry Coat Normal", "geometry_coat_normal", "vector"),
    ("Geometry Coat Tangent", "geometry_coat_tangent", "vector"),
)

# MaterialX PBR specification, OpenPBR Surface 1.1.2 interface.
# ``out`` is the surfaceshader output. The other rows are inputs.
MATERIALX_OPENPBR_PORTS: tuple[tuple[str, str, str], ...] = (
    ("base_weight", "float", "input"),
    ("base_color", "color3", "input"),
    ("base_diffuse_roughness", "float", "input"),
    ("base_metalness", "float", "input"),
    ("specular_weight", "float", "input"),
    ("specular_color", "color3", "input"),
    ("specular_roughness", "float", "input"),
    ("specular_ior", "float", "input"),
    ("specular_roughness_anisotropy", "float", "input"),
    ("transmission_weight", "float", "input"),
    ("transmission_color", "color3", "input"),
    ("transmission_depth", "float", "input"),
    ("transmission_scatter", "color3", "input"),
    ("transmission_scatter_anisotropy", "float", "input"),
    ("transmission_dispersion_scale", "float", "input"),
    ("transmission_dispersion_abbe_number", "float", "input"),
    ("subsurface_weight", "float", "input"),
    ("subsurface_color", "color3", "input"),
    ("subsurface_radius", "float", "input"),
    ("subsurface_radius_scale", "color3", "input"),
    ("subsurface_scatter_anisotropy", "float", "input"),
    ("fuzz_weight", "float", "input"),
    ("fuzz_color", "color3", "input"),
    ("fuzz_roughness", "float", "input"),
    ("coat_weight", "float", "input"),
    ("coat_color", "color3", "input"),
    ("coat_roughness", "float", "input"),
    ("coat_roughness_anisotropy", "float", "input"),
    ("coat_ior", "float", "input"),
    ("coat_darkening", "float", "input"),
    ("thin_film_weight", "float", "input"),
    ("thin_film_thickness", "float", "input"),
    ("thin_film_ior", "float", "input"),
    ("emission_luminance", "float", "input"),
    ("emission_color", "color3", "input"),
    ("geometry_opacity", "float", "input"),
    ("geometry_thin_walled", "boolean", "input"),
    ("geometry_normal", "vector3", "input"),
    ("geometry_coat_normal", "vector3", "input"),
    ("geometry_tangent", "vector3", "input"),
    ("geometry_coat_tangent", "vector3", "input"),
    ("out", "surfaceshader", "output"),
)

HOUDINI_OPENPBR_VOP = "mtlxopen_pbr_surface"
HOUDINI_OPENPBR_SINCE = (21, 0)
MATERIALX_OPENPBR_SINCE = (1, 39)


@dataclass(frozen=True)
class OpenPBRTarget:
    """Where a generated material writes OpenPBR Surface."""

    dcc: str
    node_type: str
    since: tuple[int, int]
    note: str


TARGETS: tuple[OpenPBRTarget, ...] = (
    OpenPBRTarget(
        "houdini",
        HOUDINI_OPENPBR_VOP,
        HOUDINI_OPENPBR_SINCE,
        "Houdini VOP mtlxopen_pbr_surface is documented since Houdini 21.0.",
    ),
    OpenPBRTarget(
        "materialx",
        "open_pbr_surface",
        MATERIALX_OPENPBR_SINCE,
        "MaterialX 1.39.0 added the OpenPBR Surface shading model. OpenUSD reads this MaterialX node.",
    ),
)


def open_pbr_for(dcc: str, version: tuple[int, ...]) -> bool:
    """True when ``version`` is at or after the sourced minimum for ``dcc``."""
    target = next((item for item in TARGETS if item.dcc == dcc), None)
    if target is None or len(version) < 2:
        return False
    return (int(version[0]), int(version[1])) >= target.since
