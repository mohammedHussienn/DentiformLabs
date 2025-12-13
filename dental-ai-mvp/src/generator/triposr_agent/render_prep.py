"""
Blender headless script for rendering tooth preparation STL from multiple views.

This script renders the preparation STL from 4-6 different camera angles
to provide TripoSR with sufficient views for 3D reconstruction.

Usage:
    blender --background --python render_prep.py -- input.stl output_dir
"""

import bpy
import sys
import os
from pathlib import Path
import math


def clear_scene():
    """Clear all objects from Blender scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    # Clear materials
    for material in bpy.data.materials:
        bpy.data.materials.remove(material)


def load_mesh(filepath: str, name: str = "Prep"):
    """
    Load mesh from STL file.
    
    Args:
        filepath: Path to STL file
        name: Name for the object in Blender
        
    Returns:
        Blender object reference
    """
    # Import STL - try different Blender API versions
    try:
        # Try Blender 5.0+ API first
        bpy.ops.wm.stl_import(filepath=filepath)
    except AttributeError:
        # Fallback to older Blender API (pre-5.0)
        try:
            bpy.ops.import_mesh.stl(filepath=filepath)
        except AttributeError:
            # Last resort: try OBJ import
            bpy.ops.import_scene.obj(filepath=filepath)
    
    # Get the imported object
    obj = bpy.context.active_object
    if obj:
        obj.name = name
    
    return obj


def center_and_normalize(obj):
    """
    Center the object at origin and normalize its scale.
    
    Args:
        obj: Blender object to center and normalize
    """
    # This function is called from main() where Vector is imported
    # Enter object mode
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Note: Vector import happens in main() before calling this
    from mathutils import Vector
    
    # Calculate bounding box center
    bbox_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    center = sum(bbox_corners, Vector()) / len(bbox_corners)
    
    # Move object to origin
    obj.location = -center
    
    # Calculate scale to normalize (fit in unit cube)
    bbox_size = max(
        max(bbox_corners[i][j] for i in range(8)) - min(bbox_corners[i][j] for i in range(8))
        for j in range(3)
    )
    if bbox_size > 0:
        scale_factor = 1.0 / bbox_size
        obj.scale = (scale_factor, scale_factor, scale_factor)
    
    # Apply transformations
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def setup_scene():
    """Setup Blender scene with lighting and camera."""
    # Set render engine to Cycles for better quality
    bpy.context.scene.render.engine = 'CYCLES'
    bpy.context.scene.cycles.samples = 32  # Lower samples for speed
    
    # Set output format
    bpy.context.scene.render.image_settings.file_format = 'PNG'
    bpy.context.scene.render.image_settings.color_mode = 'RGB'
    bpy.context.scene.render.resolution_x = 512
    bpy.context.scene.render.resolution_y = 512
    
    # Remove default cube and light
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    # Add camera
    bpy.ops.object.camera_add(location=(2, -2, 1.5))
    camera = bpy.context.active_object
    camera.name = "RenderCamera"
    
    # Point camera at origin
    camera.rotation_euler = (math.radians(60), 0, math.radians(45))
    
    # Set as active camera
    bpy.context.scene.camera = camera
    
    # Add lighting
    # Key light
    bpy.ops.object.light_add(type='SUN', location=(3, 3, 5))
    sun = bpy.context.active_object
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(-45), math.radians(30), 0)
    
    # Fill light
    bpy.ops.object.light_add(type='SUN', location=(-2, -2, 3))
    fill = bpy.context.active_object
    fill.data.energy = 1.0
    fill.rotation_euler = (math.radians(-30), math.radians(-20), 0)
    
    # Add world background (white)
    bpy.context.scene.world.use_nodes = True
    bg = bpy.context.scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (1, 1, 1, 1)
    bg.inputs['Strength'].default_value = 1.0


def setup_material(obj):
    """
    Setup material for the preparation mesh.
    
    Args:
        obj: Blender object to add material to
    """
    # Create material
    mat = bpy.data.materials.new(name="PrepMaterial")
    mat.use_nodes = True
    
    # Set up principled BSDF
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.8, 0.8, 0.9, 1.0)  # Light blue-gray
    bsdf.inputs['Roughness'].default_value = 0.3
    bsdf.inputs['Metallic'].default_value = 0.1
    
    # Assign material
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def render_view(camera_angle: str, output_path: str):
    """
    Render the scene from a specific camera angle.
    
    Args:
        camera_angle: Name of the view angle
        output_path: Path to save the rendered image
    """
    camera = bpy.data.objects.get("RenderCamera")
    if not camera:
        raise RuntimeError("Camera not found")
    
    # Set camera position based on angle
    if camera_angle == "front":
        camera.location = (0, -2, 0)
        camera.rotation_euler = (math.radians(90), 0, 0)
    elif camera_angle == "top":
        camera.location = (0, 0, 2)
        camera.rotation_euler = (0, 0, 0)
    elif camera_angle == "left":
        camera.location = (-2, 0, 0)
        camera.rotation_euler = (math.radians(90), 0, math.radians(90))
    elif camera_angle == "right":
        camera.location = (2, 0, 0)
        camera.rotation_euler = (math.radians(90), 0, math.radians(-90))
    elif camera_angle == "oblique_front":
        camera.location = (1.5, -1.5, 1)
        camera.rotation_euler = (math.radians(60), 0, math.radians(45))
    elif camera_angle == "oblique_back":
        camera.location = (-1.5, 1.5, 1)
        camera.rotation_euler = (math.radians(60), 0, math.radians(-135))
    else:
        # Default view
        camera.location = (2, -2, 1.5)
        camera.rotation_euler = (math.radians(60), 0, math.radians(45))
    
    # Set output path
    bpy.context.scene.render.filepath = str(output_path)
    
    # Render
    bpy.ops.render.render(write_still=True)
    
    print(f"Rendered {camera_angle} view to {output_path}")


def main():
    """
    Main function to render preparation STL from multiple views.
    
    Expects command line arguments:
    sys.argv[5]: input STL path
    sys.argv[6]: output directory for rendered images
    """
    # Parse command line arguments
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    
    if len(args) < 2:
        print("Usage: blender --background --python render_prep.py -- input.stl output_dir")
        sys.exit(1)
    
    input_stl = args[0]
    output_dir = args[1]
    
    # Validate input file
    if not os.path.exists(input_stl):
        print(f"Error: Input STL not found: {input_stl}")
        sys.exit(1)
    
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print(f"Loading preparation STL: {input_stl}")
    print(f"Output directory: {output_dir}")
    
    # Clear scene
    clear_scene()
    
    # Setup scene
    setup_scene()
    
    # Load mesh
    prep_obj = load_mesh(input_stl, "Preparation")
    if not prep_obj:
        print("Error: Failed to load mesh")
        sys.exit(1)
    
    # Center and normalize
    try:
        center_and_normalize(prep_obj)
    except Exception as e:
        print(f"Warning: Could not center/normalize: {e}")
        # Continue anyway
    
    # Setup material
    setup_material(prep_obj)
    
    # Render multiple views
    views = ["front", "top", "left", "right", "oblique_front", "oblique_back"]
    rendered_files = []
    
    for view in views:
        output_file = output_path / f"prep_{view}.png"
        try:
            render_view(view, str(output_file))
            rendered_files.append(str(output_file))
        except Exception as e:
            print(f"Warning: Failed to render {view} view: {e}")
    
    if not rendered_files:
        print("Error: No views rendered successfully")
        sys.exit(1)
    
    print(f"Successfully rendered {len(rendered_files)} views")
    print(f"Rendered files: {rendered_files}")


if __name__ == "__main__":
    main()

