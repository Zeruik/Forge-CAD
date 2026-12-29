"""Small, closed plugin registry. Documents describe parts, never import paths."""

from __future__ import annotations

from dataclasses import dataclass

from . import __version__, catalog
from .projects import encode, normalized, sha


@dataclass(frozen=True, slots=True)
class Tool:
    key: str
    version: str
    capabilities: tuple[str, ...]


TOOLS = (
    Tool("forge.intent.rules", __version__, ("propose",)),
    *(Tool(f"forge.part.{kind}", __version__, ("constraints", "csg")) for kind in catalog.PARTS),
    Tool("forge.features.plate/1", "1", ("constraints", "csg")),
    Tool("forge.solid.occt", __version__, ("brep", "tessellate", "step", "stl", "readback")),
    Tool("forge.export", __version__, ("project", "step", "stl", "bundle")),
)


def manifest() -> list[dict]:
    return [
        {"id": tool.key, "version": tool.version, "capabilities": list(tool.capabilities)}
        for tool in TOOLS
    ]


def compile_design(design: dict) -> dict:
    if isinstance(design, dict) and design.get("format") in ("forge.features/1", "forge.features/2", "forge.features/3", "forge.features/4", "forge.features/5", "forge.features/6", "forge.features/7", "forge.features/8", "forge.features/9", "forge.features/10", "forge.features/11", "forge.features/12", "forge.features/13", "forge.features/14", "forge.features/15"):
        from . import features
        return features.compile_design(design)
    design = normalized(design)
    plan = catalog.plan(design)
    part_id = "forge.part." + design["kind"]
    if not any(tool.key == part_id and "csg" in tool.capabilities for tool in TOOLS):
        raise ValueError("No matching part plugin")
    return {
        "design": design,
        "fingerprint": sha(encode(design)),
        "recipe": part_id,
        "kernel": "forge.solid.occt",
        "plan": plan,
    }
