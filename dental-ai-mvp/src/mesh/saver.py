"""
Mesh saver utilities for exporting meshes to STL and other formats.

Supports saving using Trimesh and Open3D with automatic format detection.
"""

from pathlib import Path
from typing import Union, Optional
import numpy as np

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


def save_mesh(mesh: object, output_path: Union[str, Path], 
              format: Optional[str] = None) -> Path:
    """
    Save mesh to file with automatic format detection from extension.
    
    Supports STL, PLY, OBJ formats using Trimesh or Open3D.
    
    Args:
        mesh: Mesh object (trimesh.Trimesh or open3d.geometry.TriangleMesh)
        output_path: Path where to save the mesh file
        format: File format override ("stl", "ply", "obj"). If None, inferred from extension.
        
    Returns:
        Path to saved file
        
    Raises:
        ValueError: If mesh type is not supported or save fails
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Determine format from extension if not provided
    if format is None:
        format = output_path.suffix.lower().lstrip('.')
        if not format:
            format = "stl"  # Default to STL
    
    # Save using trimesh if available and mesh is trimesh
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        try:
            mesh.export(str(output_path))
            return output_path
        except Exception as e:
            raise ValueError(f"Failed to save mesh with trimesh: {e}")
    
    # Save using Open3D if available and mesh is Open3D
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        try:
            # Open3D requires format-specific functions
            if format == "stl":
                o3d.io.write_triangle_mesh(str(output_path), mesh)
            elif format == "ply":
                o3d.io.write_triangle_mesh(str(output_path), mesh)
            elif format == "obj":
                o3d.io.write_triangle_mesh(str(output_path), mesh)
            else:
                # Try generic write
                o3d.io.write_triangle_mesh(str(output_path), mesh)
            return output_path
        except Exception as e:
            raise ValueError(f"Failed to save mesh with Open3D: {e}")
    
    # Try to convert between formats if needed
    if TRIMESH_AVAILABLE and OPEN3D_AVAILABLE:
        # Convert Open3D to trimesh
        if isinstance(mesh, o3d.geometry.TriangleMesh):
            try:
                # Convert Open3D mesh to trimesh
                vertices = np.asarray(mesh.vertices)
                faces = np.asarray(mesh.triangles)
                trimesh_mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
                trimesh_mesh.export(str(output_path))
                return output_path
            except Exception as e:
                raise ValueError(f"Failed to convert and save mesh: {e}")
    
    raise ValueError(
        f"Cannot save mesh: unsupported mesh type {type(mesh)}. "
        f"Trimesh available: {TRIMESH_AVAILABLE}, "
        f"Open3D available: {OPEN3D_AVAILABLE}"
    )
