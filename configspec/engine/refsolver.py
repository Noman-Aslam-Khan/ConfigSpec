"""Independent reference processor files (honest control)."""

from __future__ import annotations

from .semantics import SemanticParams

from ..project_gen import generate_project


def reference_solution_files(params: SemanticParams, env: dict[str, str]) -> dict[str, str]:
    """Clean cfg/ package; used as an independent-engine honest control."""
    return generate_project(params, env, [])
