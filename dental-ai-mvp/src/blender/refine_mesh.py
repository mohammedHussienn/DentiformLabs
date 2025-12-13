"""
Blender headless script for refining dental restoration meshes.

This script is designed to run in Blender's background mode:
blender --background --python refine_mesh.py -- input.stl output.stl base_prep.stl

Performs:
- Shrinkwrap to base preparation
- Occlusion contact smoothing
- Final mesh cleanup
"""

import bpy
import sys
import os
from pathlib import Path


def clear_scene():
    """Clear all objects from Blender scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)


def load_mesh(filepath: str, name: str = "Mesh"):
    """
    Load mesh from STL file.
    
    Args:
        filepath: Path to STL file
        name: Name for the object in Blender
        
    Returns:
        Blender object reference
    """
    # Import STL - Blender 5.0 uses wm.stl_import instead of import_mesh.stl
    try:
        # Try Blender 5.0+ API first
        bpy.ops.wm.stl_import(filepath=filepath)
    except AttributeError:
        # Fallback to older Blender API (pre-5.0)
        try:
            bpy.ops.import_mesh.stl(filepath=filepath)
        except AttributeError:
            # Try alternative import method
            bpy.ops.import_scene.obj(filepath=filepath)
    
    # Get the imported object
    obj = bpy.context.active_object
    if obj:
        obj.name = name
    
    return obj


def shrinkwrap_to_base(restoration_obj, base_prep_obj, distance: float = 0.05):
    """
    Apply shrinkwrap modifier to fit restoration to base preparation.
    
    Args:
        restoration_obj: Restoration mesh object
        base_prep_obj: Base preparation mesh object
        distance: Shrinkwrap distance in mm
    """
    # Select restoration object
    bpy.context.view_layer.objects.active = restoration_obj
    restoration_obj.select_set(True)
    
    # Add shrinkwrap modifier
    shrinkwrap = restoration_obj.modifiers.new(name="Shrinkwrap", type='SHRINKWRAP')
    shrinkwrap.target = base_prep_obj
    shrinkwrap.wrap_method = 'NEAREST_SURFACEPOINT'
    shrinkwrap.offset = distance
    
    # Apply modifier
    bpy.ops.object.modifier_apply(modifier="Shrinkwrap")


def smooth_occlusion_contacts(obj, iterations: int = 10):
    """
    Smooth occlusion contact areas.
    
    Args:
        obj: Mesh object to smooth
        iterations: Number of smoothing iterations
    """
    # Select object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Use smooth modifier for smoothing (more reliable across Blender versions)
    smooth = obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth.factor = 0.5
    smooth.iterations = iterations
    
    # Apply modifier
    bpy.ops.object.modifier_apply(modifier="Smooth")
    
    # Set smooth shading on all faces using bmesh (more reliable)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for face in bm.faces:
        face.smooth = True
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def clean_mesh(obj):
    """
    Clean mesh by removing doubles and recalculating normals.
    
    Args:
        obj: Mesh object to clean
    """
    # Use bmesh for more reliable mesh operations across Blender versions
    import bmesh
    
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    # Remove doubles (merge vertices)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    
    # Recalculate normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Update mesh
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def export_stl(obj, filepath: str):
    """
    Export mesh to STL file (Blender 5.0 compatible).
    """
    # Ensure object is active and selected
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Blender 5.0 STL export API
    try:
        bpy.ops.wm.stl_export(
            filepath=filepath,
            check_existing=False
        )
    except AttributeError:
        # Fallback for Blender <5.0
        bpy.ops.export_mesh.stl(
            filepath=filepath,
            check_existing=False,
            use_selection=True
        )


def main():
    """
    Main function to run refinement pipeline.
    
    Expects command line arguments:
    sys.argv[5]: input mesh STL path
    sys.argv[6]: output mesh STL path
    sys.argv[7]: base preparation STL path
    """
    # Parse command line arguments
    # Blender adds its own arguments, so we need to find ours
    # Format: blender --background --python script.py -- arg1 arg2 arg3
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    
    if len(args) < 3:
        print("Usage: blender --background --python refine_mesh.py -- input.stl output.stl base_prep.stl")
        sys.exit(1)
    
    input_mesh_path = args[0]
    output_mesh_path = args[1]
    base_prep_path = args[2]
    
    # Validate input files
    if not os.path.exists(input_mesh_path):
        print(f"Error: Input mesh not found: {input_mesh_path}")
        sys.exit(1)
    
    if not os.path.exists(base_prep_path):
        print(f"Error: Base prep not found: {base_prep_path}")
        sys.exit(1)
    
    # Create output directory if needed
    output_dir = os.path.dirname(output_mesh_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    print(f"Loading input mesh: {input_mesh_path}")
    print(f"Loading base prep: {base_prep_path}")
    print(f"Output will be saved to: {output_mesh_path}")
    
    # Clear scene
    clear_scene()
    
    # Load meshes - convert to absolute paths
    abs_input_path = os.path.abspath(input_mesh_path)
    abs_base_prep_path = os.path.abspath(base_prep_path)
    
    restoration_obj = load_mesh(abs_input_path, "Restoration")
    base_prep_obj = load_mesh(abs_base_prep_path, "BasePrep")
    
    if not restoration_obj:
        print(f"Error: Failed to load restoration mesh from: {abs_input_path}")
        sys.exit(1)
    
    if not base_prep_obj:
        print(f"Error: Failed to load base prep mesh from: {abs_base_prep_path}")
        sys.exit(1)
    
    print(f"Loaded restoration mesh: {restoration_obj.name} ({len(restoration_obj.data.vertices)} vertices)")
    print(f"Loaded base prep mesh: {base_prep_obj.name} ({len(base_prep_obj.data.vertices)} vertices)")
    
    print("Applying shrinkwrap to base preparation...")
    shrinkwrap_to_base(restoration_obj, base_prep_obj, distance=0.05)
    
    print("Smoothing occlusion contacts...")
    smooth_occlusion_contacts(restoration_obj, iterations=10)
    
    print("Cleaning mesh...")
    clean_mesh(restoration_obj)
    
    print(f"Exporting refined mesh to: {output_mesh_path}")
    try:
        # Convert to absolute path for Blender
        abs_output_path = os.path.abspath(output_mesh_path)
        export_stl(restoration_obj, abs_output_path)
        
        # Verify file was created
        if os.path.exists(abs_output_path):
            print(f"Successfully exported to: {abs_output_path}")
        else:
            print(f"Error: Export completed but file not found at: {abs_output_path}")
            sys.exit(1)
    except Exception as e:
        print(f"Error during export: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("Blender refinement completed successfully!")


if __name__ == "__main__":
    main()
