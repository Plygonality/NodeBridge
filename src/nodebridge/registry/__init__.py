"""Source-node registries for the DCCs NodeBridge reads and writes.

Semantic operations live in ``ir.operations``. This package records the
source nodes those operations come from, including the version span and
the sockets that were read from a release or from the application source.
"""

from .source_nodes import (
    MenuChoice,
    SocketDef,
    SourceNode,
    TreeUse,
    VersionSpan,
    catalog_dict,
    catalog_from_dict,
    describe_untranslated,
    get_source_node,
    released_nodes,
    source_nodes,
    validate_catalog,
)

__all__ = [
    "MenuChoice",
    "SocketDef",
    "SourceNode",
    "TreeUse",
    "VersionSpan",
    "catalog_dict",
    "catalog_from_dict",
    "describe_untranslated",
    "get_source_node",
    "released_nodes",
    "source_nodes",
    "validate_catalog",
]
