"""
Mesh processing utilities for loading, saving, and manipulating STL meshes.
"""

from .loader import load_mesh
from .saver import save_mesh
from .ops import (
    smooth_mesh,
    fix_self_intersections,
    offset_mesh,
    decimate_mesh,
    clean_mesh,
    voxelize_mesh
)

__all__ = [
    "load_mesh",
    "save_mesh",
    "smooth_mesh",
    "fix_self_intersections",
    "offset_mesh",
    "decimate_mesh",
    "clean_mesh",
    "voxelize_mesh"
]
