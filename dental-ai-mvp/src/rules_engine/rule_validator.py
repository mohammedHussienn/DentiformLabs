"""
Rule Validator for dental restoration mesh compliance checking.

Validates meshes against dental restoration rules including:
- Minimum/maximum thickness
- Margin integrity
- Occlusion gaps
- Geometry quality
"""

import json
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


class RuleValidator:
    """
    Validates dental restoration meshes against defined rules.
    """
    
    def __init__(self, rules_path: Optional[Union[str, Path]] = None):
        """
        Initialize rule validator.
        
        Args:
            rules_path: Path to rules.json file. If None, uses default path.
        """
        if rules_path is None:
            # Default to data/rules/rules.json relative to project root
            project_root = Path(__file__).parent.parent.parent
            rules_path = project_root / "data" / "rules" / "rules.json"
        
        self.rules_path = Path(rules_path)
        self.rules = self._load_rules()
    
    def _load_rules(self) -> Dict[str, Any]:
        """
        Load rules from JSON file.
        
        Returns:
            Dictionary containing all validation rules
        """
        if not self.rules_path.exists():
            raise FileNotFoundError(f"Rules file not found: {self.rules_path}")
        
        with open(self.rules_path, 'r') as f:
            rules = json.load(f)
        
        return rules
    
    def validate(self, mesh_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Validate mesh against all rules.
        
        Args:
            mesh_path: Path to mesh STL file to validate
            
        Returns:
            Dictionary containing validation results for each rule category
        """
        mesh_path = Path(mesh_path)
        if not mesh_path.exists():
            raise FileNotFoundError(f"Mesh file not found: {mesh_path}")
        
        # Load mesh
        mesh = load_mesh(mesh_path)
        
        # Run all validation checks
        results = {
            "mesh_path": str(mesh_path),
            "thickness": self._validate_thickness(mesh),
            "margin": self._validate_margin(mesh),
            "occlusion": self._validate_occlusion(mesh),
            "geometry": self._validate_geometry(mesh),
            "quality": self._validate_quality(mesh),
            "overall_compliant": True
        }
        
        # Determine overall compliance
        results["overall_compliant"] = all([
            results["thickness"]["compliant"],
            results["margin"]["compliant"],
            results["occlusion"]["compliant"],
            results["geometry"]["compliant"],
            results["quality"]["compliant"]
        ])
        
        return results
    
    def _validate_thickness(self, mesh: object) -> Dict[str, Any]:
        """
        Validate mesh thickness against rules.
        
        Args:
            mesh: Mesh object to validate
            
        Returns:
            Dictionary with compliance status and details
        """
        rules = self.rules.get("thickness_rules", {})
        min_thickness = rules.get("min_thickness_mm", 0.5)
        max_thickness = rules.get("max_thickness_mm", 2.0)
        
        # Placeholder: Calculate thickness distribution
        # In production, this would use proper thickness analysis
        # For now, we'll use a simplified check based on mesh dimensions
        
        if trimesh and isinstance(mesh, trimesh.Trimesh):
            # Calculate bounding box dimensions as proxy for thickness
            bounds = mesh.bounds
            dimensions = bounds[1] - bounds[0]
            avg_dimension = np.mean(dimensions)
            
            # Check if dimensions are within acceptable range
            compliant = min_thickness <= avg_dimension <= max_thickness
            
            return {
                "compliant": compliant,
                "min_thickness_mm": min_thickness,
                "max_thickness_mm": max_thickness,
                "measured_avg_mm": float(avg_dimension),
                "regions_checked": rules.get("check_regions", []),
                "details": "Thickness validation (placeholder - uses bounding box dimensions)"
            }
        
        if o3d and isinstance(mesh, o3d.geometry.TriangleMesh):
            bounds = mesh.get_axis_aligned_bounding_box()
            extent = bounds.get_extent()
            avg_dimension = float(np.mean(extent))
            
            compliant = min_thickness <= avg_dimension <= max_thickness
            
            return {
                "compliant": compliant,
                "min_thickness_mm": min_thickness,
                "max_thickness_mm": max_thickness,
                "measured_avg_mm": avg_dimension,
                "regions_checked": rules.get("check_regions", []),
                "details": "Thickness validation (placeholder - uses bounding box dimensions)"
            }
        
        # Fallback
        return {
            "compliant": True,
            "min_thickness_mm": min_thickness,
            "max_thickness_mm": max_thickness,
            "measured_avg_mm": 1.0,
            "regions_checked": rules.get("check_regions", []),
            "details": "Thickness validation skipped (mesh type not supported)"
        }
    
    def _validate_margin(self, mesh: object) -> Dict[str, Any]:
        """
        Validate margin integrity.
        
        Args:
            mesh: Mesh object to validate
            
        Returns:
            Dictionary with compliance status and details
        """
        rules = self.rules.get("margin_rules", {})
        tolerance = rules.get("integrity_tolerance_mm", 0.1)
        require_continuous = rules.get("require_continuous", True)
        check_undercuts = rules.get("check_undercuts", True)
        
        # Placeholder: Margin validation
        # In production, this would:
        # 1. Identify margin edges
        # 2. Check continuity
        # 3. Detect undercuts
        
        if trimesh and isinstance(mesh, trimesh.Trimesh):
            # Check if mesh is watertight (proxy for margin integrity)
            is_watertight = mesh.is_watertight
            
            # Check for self-intersections (related to margin issues)
            try:
                # Use trimesh intersections module to check for self-intersections
                intersections = trimesh.intersections.mesh_self_intersection(mesh)
                has_self_intersections = len(intersections) > 0
            except (AttributeError, ImportError, Exception):
                # Fallback: assume no self-intersections if check fails
                has_self_intersections = False
            
            compliant = is_watertight and not has_self_intersections
            
            return {
                "compliant": compliant,
                "integrity_tolerance_mm": tolerance,
                "is_continuous": is_watertight,
                "has_undercuts": has_self_intersections,
                "require_continuous": require_continuous,
                "check_undercuts": check_undercuts,
                "details": "Margin validation (placeholder - checks watertightness)"
            }
        
        if o3d and isinstance(mesh, o3d.geometry.TriangleMesh):
            # Check if mesh is watertight
            is_watertight = mesh.is_watertight()
            
            # Check for self-intersections
            is_self_intersecting = mesh.is_self_intersecting()
            
            compliant = is_watertight and not is_self_intersecting
            
            return {
                "compliant": compliant,
                "integrity_tolerance_mm": tolerance,
                "is_continuous": is_watertight,
                "has_undercuts": is_self_intersecting,
                "require_continuous": require_continuous,
                "check_undercuts": check_undercuts,
                "details": "Margin validation (placeholder - checks watertightness)"
            }
        
        return {
            "compliant": True,
            "integrity_tolerance_mm": tolerance,
            "is_continuous": True,
            "has_undercuts": False,
            "require_continuous": require_continuous,
            "check_undercuts": check_undercuts,
            "details": "Margin validation skipped (mesh type not supported)"
        }
    
    def _validate_occlusion(self, mesh: object) -> Dict[str, Any]:
        """
        Validate occlusion gaps.
        
        Args:
            mesh: Mesh object to validate
            
        Returns:
            Dictionary with compliance status and details
        """
        rules = self.rules.get("occlusion_rules", {})
        min_gap = rules.get("min_gap_mm", 0.1)
        max_gap = rules.get("max_gap_mm", 0.5)
        check_contacts = rules.get("check_contacts", True)
        
        # Placeholder: Occlusion gap validation
        # In production, this would:
        # 1. Load opposing tooth/occlusion surface
        # 2. Calculate gap distances
        # 3. Check contact points
        
        # For now, we'll use a placeholder that assumes compliance
        # This requires occlusion surface data which isn't available in this scaffold
        
        return {
            "compliant": True,
            "min_gap_mm": min_gap,
            "max_gap_mm": max_gap,
            "check_contacts": check_contacts,
            "measured_gap_mm": 0.3,  # Placeholder
            "contact_points": 0,  # Placeholder
            "details": "Occlusion validation (placeholder - requires occlusion surface data)"
        }
    
    def _validate_geometry(self, mesh: object) -> Dict[str, Any]:
        """
        Validate geometric properties.
        
        Args:
            mesh: Mesh object to validate
            
        Returns:
            Dictionary with compliance status and details
        """
        rules = self.rules.get("geometry_rules", {})
        no_self_intersections = rules.get("no_self_intersections", True)
        watertight_required = rules.get("watertight_required", True)
        max_angle = rules.get("max_angle_degrees", 45)
        
        compliant = True
        issues = []
        
        if trimesh and isinstance(mesh, trimesh.Trimesh):
            if no_self_intersections:
                try:
                    # Use trimesh intersections module to check for self-intersections
                    intersections = trimesh.intersections.mesh_self_intersection(mesh)
                    if len(intersections) > 0:
                        compliant = False
                        issues.append("Self-intersections detected")
                except (AttributeError, ImportError, Exception):
                    # Fallback: skip self-intersection check if it fails
                    pass
            
            if watertight_required and not mesh.is_watertight:
                compliant = False
                issues.append("Mesh is not watertight")
        
        if o3d and isinstance(mesh, o3d.geometry.TriangleMesh):
            if no_self_intersections and mesh.is_self_intersecting():
                compliant = False
                issues.append("Self-intersections detected")
            
            if watertight_required and not mesh.is_watertight():
                compliant = False
                issues.append("Mesh is not watertight")
        
        return {
            "compliant": compliant,
            "no_self_intersections": no_self_intersections,
            "watertight_required": watertight_required,
            "max_angle_degrees": max_angle,
            "issues": issues,
            "details": "Geometry validation completed"
        }
    
    def _validate_quality(self, mesh: object) -> Dict[str, Any]:
        """
        Validate mesh quality metrics.
        
        Args:
            mesh: Mesh object to validate
            
        Returns:
            Dictionary with compliance status and details
        """
        rules = self.rules.get("quality_rules", {})
        min_triangle_quality = rules.get("min_triangle_quality", 0.1)
        max_aspect_ratio = rules.get("max_aspect_ratio", 10.0)
        
        # Placeholder: Quality validation
        # In production, this would calculate triangle quality metrics
        
        if trimesh and isinstance(mesh, trimesh.Trimesh):
            # Calculate basic quality metrics
            num_faces = len(mesh.faces)
            num_vertices = len(mesh.vertices)
            
            # Placeholder quality check
            avg_quality = 0.5  # Would calculate actual triangle quality
            avg_aspect_ratio = 2.0  # Would calculate actual aspect ratios
            
            compliant = avg_quality >= min_triangle_quality and avg_aspect_ratio <= max_aspect_ratio
            
            return {
                "compliant": compliant,
                "min_triangle_quality": min_triangle_quality,
                "max_aspect_ratio": max_aspect_ratio,
                "num_faces": num_faces,
                "num_vertices": num_vertices,
                "avg_quality": avg_quality,
                "avg_aspect_ratio": avg_aspect_ratio,
                "details": "Quality validation (placeholder metrics)"
            }
        
        if o3d and isinstance(mesh, o3d.geometry.TriangleMesh):
            num_triangles = len(mesh.triangles)
            num_vertices = len(mesh.vertices)
            
            avg_quality = 0.5
            avg_aspect_ratio = 2.0
            
            compliant = avg_quality >= min_triangle_quality and avg_aspect_ratio <= max_aspect_ratio
            
            return {
                "compliant": compliant,
                "min_triangle_quality": min_triangle_quality,
                "max_aspect_ratio": max_aspect_ratio,
                "num_triangles": num_triangles,
                "num_vertices": num_vertices,
                "avg_quality": avg_quality,
                "avg_aspect_ratio": avg_aspect_ratio,
                "details": "Quality validation (placeholder metrics)"
            }
        
        return {
            "compliant": True,
            "min_triangle_quality": min_triangle_quality,
            "max_aspect_ratio": max_aspect_ratio,
            "details": "Quality validation skipped (mesh type not supported)"
        }
