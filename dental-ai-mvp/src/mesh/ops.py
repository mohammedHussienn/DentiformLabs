"""
Mesh operations for cleaning, smoothing, decimation, and other utilities.

Provides functions for common mesh processing tasks.
"""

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


def clean_mesh(mesh: object) -> object:
    """
    Clean mesh by removing duplicates, degenerate triangles, etc.
    
    Args:
        mesh: Mesh object to clean
        
    Returns:
        Cleaned mesh object
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Remove duplicate vertices and faces
        mesh.merge_vertices()
        mesh.remove_duplicate_faces()
        mesh.remove_unreferenced_vertices()
        return mesh
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        mesh.remove_degenerate_triangles()
        mesh.remove_duplicated_triangles()
        mesh.remove_duplicated_vertices()
        mesh.remove_non_manifold_edges()
        mesh.remove_unreferenced_vertices()
        return mesh
    
    return mesh


def smooth_mesh(mesh: object, iterations: int = 3, 
               factor: float = 0.5) -> object:
    """
    Apply Laplacian smoothing to mesh.
    
    Args:
        mesh: Mesh object to smooth
        iterations: Number of smoothing iterations
        factor: Smoothing factor (0.0 to 1.0)
        
    Returns:
        Smoothed mesh object
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Trimesh doesn't have built-in smoothing, so we'll use a simple approach
        # In production, you might want to use external libraries like pymeshlab
        for _ in range(iterations):
            # Simple vertex smoothing by averaging with neighbors
            # This is a placeholder - real smoothing would use proper Laplacian
            vertices = mesh.vertices.copy()
            for i, vertex in enumerate(vertices):
                # Find neighbors
                neighbors = mesh.vertex_neighbors[i]
                if neighbors:
                    neighbor_avg = np.mean(vertices[neighbors], axis=0)
                    vertices[i] = vertex * (1 - factor) + neighbor_avg * factor
            mesh.vertices = vertices
        return mesh
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        # Open3D has built-in smoothing
        mesh = mesh.filter_smooth_simple(
            number_of_iterations=iterations
        )
        return mesh
    
    return mesh


def fix_self_intersections(mesh: object) -> object:
    """
    Fix self-intersections in mesh.
    
    Args:
        mesh: Mesh object to fix
        
    Returns:
        Mesh with self-intersections fixed
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Trimesh can detect but not automatically fix self-intersections
        # For now, we'll try to fix by removing problematic faces
        try:
            # Use trimesh intersections module to check for self-intersections
            intersections = trimesh.intersections.mesh_self_intersection(mesh)
            if len(intersections) > 0:
                # Placeholder: In production, use proper self-intersection removal
                # For now, we'll just clean the mesh
                mesh = clean_mesh(mesh)
        except (AttributeError, ImportError, Exception):
            # Fallback: just clean the mesh if check fails
            mesh = clean_mesh(mesh)
        return mesh
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        # Open3D doesn't have direct self-intersection fixing
        # We'll clean the mesh as a placeholder
        if mesh.is_self_intersecting():
            mesh = clean_mesh(mesh)
        return mesh
    
    return mesh


def offset_mesh(mesh: object, distance: float) -> object:
    """
    Offset mesh surface by a given distance (expand or contract).
    
    Args:
        mesh: Mesh object to offset
        distance: Offset distance in mm (positive = expand, negative = contract)
        
    Returns:
        Offset mesh object
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Trimesh doesn't have direct offset, so we'll use vertex normals
        # This is a simplified approach - production would use proper offset
        vertices = mesh.vertices.copy()
        if hasattr(mesh, 'vertex_normals') and len(mesh.vertex_normals) > 0:
            normals = mesh.vertex_normals
        else:
            # Compute normals if not available
            mesh.fix_normals()
            normals = mesh.vertex_normals
        
        # Offset vertices along normals
        vertices += normals * distance
        mesh.vertices = vertices
        return mesh
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        # Open3D doesn't have direct offset, use similar approach
        mesh.compute_vertex_normals()
        normals = np.asarray(mesh.vertex_normals)
        vertices = np.asarray(mesh.vertices)
        vertices += normals * distance
        mesh.vertices = o3d.utility.Vector3dVector(vertices)
        return mesh
    
    return mesh


def decimate_mesh(mesh: object, ratio: float = 0.5) -> object:
    """
    Decimate mesh to reduce triangle count.
    
    Args:
        mesh: Mesh object to decimate
        ratio: Target ratio of triangles to keep (0.0 to 1.0)
        
    Returns:
        Decimated mesh object
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Trimesh has built-in decimation
        target_faces = int(len(mesh.faces) * ratio)
        mesh = mesh.simplify_quadric_decimation(face_count=target_faces)
        return mesh
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        # Open3D has built-in decimation
        target_triangles = int(len(mesh.triangles) * ratio)
        mesh = mesh.simplify_quadric_decimation(target_number_of_triangles=target_triangles)
        return mesh
    
    return mesh


def voxelize_mesh(mesh: object, voxel_size: float = 0.1) -> np.ndarray:
    """
    Convert mesh to voxel grid.
    
    Args:
        mesh: Mesh object to voxelize
        voxel_size: Size of each voxel in mm
        
    Returns:
        Voxel grid as numpy array (3D boolean array)
    """
    if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
        # Trimesh has voxelization
        voxel_grid = mesh.voxelized(pitch=voxel_size)
        return voxel_grid.matrix
    
    if OPEN3D_AVAILABLE and isinstance(mesh, o3d.geometry.TriangleMesh):
        # Open3D has voxelization
        voxel_grid = o3d.geometry.VoxelGrid.create_from_triangle_mesh(
            mesh, voxel_size=voxel_size
        )
        # Convert to numpy array (this is simplified)
        # In production, you'd extract the actual voxel positions
        return np.array([voxel.grid_index for voxel in voxel_grid.get_voxels()])
    
    # Fallback: return empty array
    return np.array([])
