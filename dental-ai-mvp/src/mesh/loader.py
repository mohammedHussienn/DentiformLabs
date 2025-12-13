"""
Mesh loader utilities with support for multiple mesh formats.

Supports loading STL files using Trimesh and Open3D with fallback.
"""

from pathlib import Path
from typing import Union, Optional

try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    trimesh = None
    TRIMESH_AVAILABLE = False

try:
    import open3d as o3d
    OPEN3D_AVAILABLE = True
except ImportError:
    o3d = None
    OPEN3D_AVAILABLE = False


def load_mesh(mesh_path: Union[str, Path], prefer: Optional[str] = None) -> object:
    """
    Load mesh from file with automatic format detection.
    
    Supports STL files using Trimesh (preferred) or Open3D as fallback.
    
    Args:
        mesh_path: Path to mesh file (STL, PLY, OBJ, etc.)
        prefer: Preferred library ("trimesh" or "open3d"). If None, tries trimesh first.
        
    Returns:
        Mesh object (trimesh.Trimesh or open3d.geometry.TriangleMesh)
        
    Raises:
        FileNotFoundError: If mesh file doesn't exist
        ValueError: If mesh cannot be loaded with available libraries
    """
    mesh_path = Path(mesh_path)
    
    if not mesh_path.exists():
        raise FileNotFoundError(f"Mesh file not found: {mesh_path}")
    
    # Try trimesh first (preferred)
    if (prefer is None or prefer == "trimesh") and TRIMESH_AVAILABLE:
        try:
            mesh = trimesh.load(str(mesh_path))
            # trimesh.load can return a Scene, so extract mesh if needed
            if isinstance(mesh, trimesh.Scene):
                # Get the first geometry from the scene
                mesh = list(mesh.geometry.values())[0]
            if isinstance(mesh, trimesh.Trimesh):
                return mesh
        except Exception as e:
            print(f"Trimesh loading failed: {e}")
            if prefer == "trimesh":
                raise ValueError(f"Failed to load mesh with trimesh: {e}")
    
    # Fallback to Open3D
    if (prefer is None or prefer == "open3d") and OPEN3D_AVAILABLE:
        try:
            mesh = o3d.io.read_triangle_mesh(str(mesh_path))
            if len(mesh.vertices) > 0:
                return mesh
        except Exception as e:
            print(f"Open3D loading failed: {e}")
            if prefer == "open3d":
                raise ValueError(f"Failed to load mesh with Open3D: {e}")
    
    # If we get here, neither library worked
    raise ValueError(
        f"Failed to load mesh {mesh_path}. "
        f"Trimesh available: {TRIMESH_AVAILABLE}, "
        f"Open3D available: {OPEN3D_AVAILABLE}"
    )
