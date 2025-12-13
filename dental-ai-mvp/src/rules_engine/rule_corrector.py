"""
Rule Corrector for fixing non-compliant dental restoration meshes.

Applies corrections to meshes that fail validation rules:
- Smooth margins
- Fix self-intersections
- Correct thickness (offset)
- Adjust occlusion gaps
"""

from pathlib import Path
from typing import Dict, Any, Union, Optional

try:
    import trimesh
except ImportError:
    trimesh = None

try:
    import open3d as o3d
except ImportError:
    o3d = None

import numpy as np

from ..mesh.loader import load_mesh
from ..mesh.ops import smooth_mesh, fix_self_intersections, offset_mesh


class RuleCorrector:
    """
    Corrects dental restoration meshes to comply with rules.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize rule corrector.
        
        Args:
            config: Configuration dictionary with correction parameters
        """
        self.config = config or {}
        self.smoothing_passes = self.config.get("smoothing_passes", 3)
        self.smoothing_factor = self.config.get("smoothing_factor", 0.5)
        self.offset_distance = self.config.get("offset_distance_mm", 0.1)
    
    def correct(self, mesh_path: Union[str, Path], 
                validation_results: Dict[str, Any],
                output_path: Optional[Union[str, Path]] = None) -> Path:
        """
        Apply corrections to mesh based on validation results.
        
        Args:
            mesh_path: Path to mesh file to correct
            validation_results: Results from RuleValidator.validate()
            output_path: Path to save corrected mesh. If None, overwrites input.
            
        Returns:
            Path to corrected mesh file
        """
        mesh_path = Path(mesh_path)
        if output_path is None:
            output_path = mesh_path
        else:
            output_path = Path(output_path)
        
        # Load mesh
        mesh = load_mesh(mesh_path)
        
        # Apply corrections based on validation results
        if not validation_results.get("geometry", {}).get("compliant", True):
            mesh = self._fix_geometry_issues(mesh, validation_results)
        
        if not validation_results.get("margin", {}).get("compliant", True):
            mesh = self._fix_margin_issues(mesh, validation_results)
        
        if not validation_results.get("thickness", {}).get("compliant", True):
            mesh = self._fix_thickness_issues(mesh, validation_results)
        
        if not validation_results.get("quality", {}).get("compliant", True):
            mesh = self._fix_quality_issues(mesh, validation_results)
        
        # Save corrected mesh
        from ..mesh.saver import save_mesh
        save_mesh(mesh, output_path)
        
        return output_path
    
    def _fix_geometry_issues(self, mesh: object, 
                            validation_results: Dict[str, Any]) -> object:
        """
        Fix geometry issues like self-intersections.
        
        Args:
            mesh: Mesh object to fix
            validation_results: Validation results dictionary
            
        Returns:
            Corrected mesh object
        """
        geometry_results = validation_results.get("geometry", {})
        
        # Fix self-intersections
        if not geometry_results.get("no_self_intersections", True):
            print("Fixing self-intersections...")
            mesh = fix_self_intersections(mesh)
        
        # Ensure watertight if required
        if geometry_results.get("watertight_required", True):
            if trimesh and isinstance(mesh, trimesh.Trimesh):
                if not mesh.is_watertight:
                    print("Fixing watertightness...")
                    mesh.fill_holes()
            elif o3d and isinstance(mesh, o3d.geometry.TriangleMesh):
                if not mesh.is_watertight():
                    print("Fixing watertightness...")
                    mesh.remove_degenerate_triangles()
                    mesh.remove_duplicated_triangles()
                    mesh.remove_duplicated_vertices()
                    mesh.remove_non_manifold_edges()
        
        return mesh
    
    def _fix_margin_issues(self, mesh: object, 
                          validation_results: Dict[str, Any]) -> object:
        """
        Fix margin integrity issues.
        
        Args:
            mesh: Mesh object to fix
            validation_results: Validation results dictionary
            
        Returns:
            Corrected mesh object
        """
        margin_results = validation_results.get("margin", {})
        
        # Smooth margins
        if not margin_results.get("is_continuous", True):
            print("Smoothing margins...")
            mesh = smooth_mesh(mesh, iterations=self.smoothing_passes, 
                             factor=self.smoothing_factor)
        
        # Fix undercuts
        if margin_results.get("has_undercuts", False):
            print("Fixing undercuts...")
            # Placeholder: In production, this would identify and fix undercuts
            # For now, we'll apply general smoothing
            mesh = smooth_mesh(mesh, iterations=self.smoothing_passes * 2,
                             factor=self.smoothing_factor * 0.5)
        
        return mesh
    
    def _fix_thickness_issues(self, mesh: object, 
                             validation_results: Dict[str, Any]) -> object:
        """
        Fix thickness issues by applying offset.
        
        Args:
            mesh: Mesh object to fix
            validation_results: Validation results dictionary
            
        Returns:
            Corrected mesh object
        """
        thickness_results = validation_results.get("thickness", {})
        measured = thickness_results.get("measured_avg_mm", 1.0)
        min_thickness = thickness_results.get("min_thickness_mm", 0.5)
        max_thickness = thickness_results.get("max_thickness_mm", 2.0)
        
        # Determine if we need to expand or contract
        if measured < min_thickness:
            # Need to expand (positive offset)
            offset = (min_thickness - measured) / 2.0
            print(f"Expanding mesh by {offset:.3f}mm to meet minimum thickness...")
            mesh = offset_mesh(mesh, offset)
        elif measured > max_thickness:
            # Need to contract (negative offset)
            offset = (max_thickness - measured) / 2.0
            print(f"Contracting mesh by {abs(offset):.3f}mm to meet maximum thickness...")
            mesh = offset_mesh(mesh, offset)
        
        return mesh
    
    def _fix_quality_issues(self, mesh: object, 
                           validation_results: Dict[str, Any]) -> object:
        """
        Fix mesh quality issues.
        
        Args:
            mesh: Mesh object to fix
            validation_results: Validation results dictionary
            
        Returns:
            Corrected mesh object
        """
        quality_results = validation_results.get("quality", {})
        
        # Apply smoothing to improve triangle quality
        if quality_results.get("avg_quality", 1.0) < quality_results.get("min_triangle_quality", 0.1):
            print("Improving triangle quality through smoothing...")
            mesh = smooth_mesh(mesh, iterations=self.smoothing_passes,
                             factor=self.smoothing_factor)
        
        # Decimate if aspect ratio is too high
        if quality_results.get("avg_aspect_ratio", 1.0) > quality_results.get("max_aspect_ratio", 10.0):
            print("Decimating mesh to improve aspect ratios...")
            from ..mesh.ops import decimate_mesh
            mesh = decimate_mesh(mesh, ratio=0.8)
        
        return mesh
    
    def smooth_margins(self, mesh_path: Union[str, Path], 
                      output_path: Optional[Union[str, Path]] = None,
                      iterations: Optional[int] = None,
                      factor: Optional[float] = None) -> Path:
        """
        Apply margin smoothing to mesh.
        
        Args:
            mesh_path: Path to mesh file
            output_path: Path to save smoothed mesh. If None, overwrites input.
            iterations: Number of smoothing iterations. If None, uses config default.
            factor: Smoothing factor. If None, uses config default.
            
        Returns:
            Path to smoothed mesh file
        """
        mesh_path = Path(mesh_path)
        if output_path is None:
            output_path = mesh_path
        else:
            output_path = Path(output_path)
        
        mesh = load_mesh(mesh_path)
        mesh = smooth_mesh(mesh, 
                          iterations=iterations or self.smoothing_passes,
                          factor=factor or self.smoothing_factor)
        
        from ..mesh.saver import save_mesh
        save_mesh(mesh, output_path)
        
        return output_path
    
    def adjust_occlusion(self, mesh_path: Union[str, Path],
                        occlusion_surface_path: Optional[Union[str, Path]] = None,
                        target_gap_mm: float = 0.3,
                        output_path: Optional[Union[str, Path]] = None) -> Path:
        """
        Adjust occlusion gaps (placeholder implementation).
        
        Args:
            mesh_path: Path to restoration mesh
            occlusion_surface_path: Path to occlusion surface mesh (optional)
            target_gap_mm: Target gap distance in mm
            output_path: Path to save adjusted mesh. If None, overwrites input.
            
        Returns:
            Path to adjusted mesh file
        """
        # Placeholder: Occlusion adjustment requires occlusion surface data
        # In production, this would:
        # 1. Load occlusion surface
        # 2. Calculate current gaps
        # 3. Apply shrinkwrap or offset to achieve target gap
        
        mesh_path = Path(mesh_path)
        if output_path is None:
            output_path = mesh_path
        else:
            output_path = Path(output_path)
        
        mesh = load_mesh(mesh_path)
        
        print(f"Adjusting occlusion gaps to {target_gap_mm}mm (placeholder)...")
        # Placeholder: Just return the mesh as-is
        # Real implementation would adjust based on occlusion surface
        
        from ..mesh.saver import save_mesh
        save_mesh(mesh, output_path)
        
        return output_path
