"""
CrownAgent: Main interface for generating dental crowns using TripoSR.

This module provides the CrownAgent class that orchestrates:
1. Rendering preparation STL from multiple views
2. Running TripoSR inference on rendered images
3. Generating and saving the coarse crown mesh
"""

import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Union, Optional
import logging

from .triposr_wrapper import TripoSRWrapper

logger = logging.getLogger(__name__)


class CrownAgent:
    """
    CrownAgent for generating dental crown meshes from preparation STLs.
    
    Uses TripoSR to generate coarse crown geometry from multi-view renders
    of the tooth preparation.
    """
    
    def __init__(self, blender_executable: Union[str, Path],
                 triposr_model_path: Optional[Union[str, Path]] = None,
                 device: str = "cuda",
                 render_resolution: int = 512,
                 temp_dir: Optional[Union[str, Path]] = None):
        """
        Initialize CrownAgent.
        
        Args:
            blender_executable: Path to Blender executable
            triposr_model_path: Path to TripoSR model directory (optional)
            device: Device to run TripoSR on ("cuda" or "cpu")
            render_resolution: Resolution for rendered images (default: 512)
            temp_dir: Temporary directory for intermediate files (optional)
        """
        self.blender_executable = Path(blender_executable)
        if not self.blender_executable.exists():
            # Try with .exe extension (Windows)
            blender_exe = self.blender_executable.with_suffix('.exe')
            if blender_exe.exists():
                self.blender_executable = blender_exe
            else:
                raise FileNotFoundError(
                    f"Blender executable not found: {blender_executable}. "
                    f"Please update config.yaml with correct path."
                )
        
        self.triposr_model_path = Path(triposr_model_path) if triposr_model_path else None
        self.device = device
        self.render_resolution = render_resolution
        self.temp_dir = Path(temp_dir) if temp_dir else None
        
        # Get render script path
        self.render_script = Path(__file__).parent / "render_prep.py"
        if not self.render_script.exists():
            raise FileNotFoundError(f"Render script not found: {self.render_script}")
        
        # Initialize TripoSR wrapper
        logger.info("Initializing TripoSR wrapper...")
        self.triposr = TripoSRWrapper(
            model_path=self.triposr_model_path,
            device=self.device
        )
        
        logger.info("CrownAgent initialized successfully")
    
    def generate(self, prep_stl_path: Union[str, Path]) -> str:
        """
        Generate coarse crown mesh from preparation STL.
        
        This is the main interface method that:
        1. Renders preparation STL from multiple views
        2. Runs TripoSR inference on rendered images
        3. Generates and saves coarse crown mesh
        
        Args:
            prep_stl_path: Path to input preparation STL file
            
        Returns:
            Path to generated coarse crown STL file
            
        Raises:
            FileNotFoundError: If prep STL doesn't exist
            RuntimeError: If generation fails
        """
        prep_stl_path = Path(prep_stl_path)
        if not prep_stl_path.exists():
            raise FileNotFoundError(f"Preparation STL not found: {prep_stl_path}")
        
        logger.info(f"Generating crown from preparation: {prep_stl_path}")
        
        # Create temporary directory for intermediate files
        if self.temp_dir:
            temp_dir = Path(self.temp_dir)
            temp_dir.mkdir(parents=True, exist_ok=True)
            cleanup_temp = False
        else:
            temp_dir = Path(tempfile.mkdtemp(prefix="crown_agent_"))
            cleanup_temp = True
        
        try:
            # Step 1: Render preparation STL from multiple views
            logger.info("Step 1: Rendering preparation from multiple views...")
            render_dir = temp_dir / "renders"
            render_dir.mkdir(exist_ok=True)
            
            rendered_images = self._render_preparation(prep_stl_path, render_dir)
            
            if not rendered_images:
                raise RuntimeError("Failed to render preparation images")
            
            logger.info(f"Rendered {len(rendered_images)} views")
            
            # Step 2: Run TripoSR inference
            logger.info("Step 2: Running TripoSR inference...")
            crown_mesh = self.triposr.generate_mesh(rendered_images)
            
            if crown_mesh is None:
                raise RuntimeError("TripoSR failed to generate mesh")
            
            logger.info("TripoSR inference completed")
            
            # Step 3: Save generated crown mesh
            output_stl = temp_dir / "coarse_crown.stl"
            logger.info(f"Step 3: Saving generated crown to {output_stl}")
            
            # Use mesh saver utility
            from ...mesh.saver import save_mesh
            save_mesh(crown_mesh, output_stl)
            
            logger.info(f"Crown generation completed: {output_stl}")
            
            # Return path (don't clean up temp dir if it was provided)
            if not cleanup_temp:
                return str(output_stl)
            
            # If using system temp, copy to a persistent location
            # For now, return the temp path (pipeline will handle moving it)
            return str(output_stl)
        
        except Exception as e:
            logger.error(f"Crown generation failed: {e}")
            raise RuntimeError(f"Crown generation failed: {e}")
        
        finally:
            # Clean up temporary directory only if we created it
            if cleanup_temp and temp_dir.exists():
                try:
                    shutil.rmtree(temp_dir)
                    logger.debug(f"Cleaned up temporary directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"Failed to clean up temp directory: {e}")
    
    def _render_preparation(self, prep_stl_path: Path, output_dir: Path) -> list:
        """
        Render preparation STL from multiple views using Blender.
        
        Args:
            prep_stl_path: Path to preparation STL file
            output_dir: Directory to save rendered images
            
        Returns:
            List of paths to rendered image files
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Prepare Blender command
        blender_args = [
            str(self.blender_executable),
            "--background",
            "--python", str(self.render_script),
            "--",
            str(prep_stl_path),
            str(output_dir)
        ]
        
        try:
            logger.debug(f"Running Blender render: {' '.join(blender_args)}")
            result = subprocess.run(
                blender_args,
                capture_output=True,
                text=True,
                check=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.stdout:
                logger.debug(f"Blender render output: {result.stdout}")
            
            # Find rendered images
            rendered_images = sorted(output_dir.glob("prep_*.png"))
            
            if not rendered_images:
                # Check stderr for errors
                if result.stderr:
                    logger.error(f"Blender render stderr: {result.stderr}")
                raise RuntimeError("No images were rendered")
            
            logger.info(f"Successfully rendered {len(rendered_images)} images")
            return [str(img) for img in rendered_images]
        
        except subprocess.TimeoutExpired:
            raise RuntimeError("Blender rendering timed out after 5 minutes")
        
        except subprocess.CalledProcessError as e:
            error_msg = f"Blender rendering failed (return code {e.returncode})"
            if e.stdout:
                logger.error(f"Blender stdout: {e.stdout}")
            if e.stderr:
                logger.error(f"Blender stderr: {e.stderr}")
            raise RuntimeError(f"{error_msg}: {e.stderr or e.stdout}")
    
    def process_stl(self, input_stl: Union[str, Path], 
                   output_stl: Union[str, Path],
                   num_points: Optional[int] = None) -> Path:
        """
        Process STL: generate crown from preparation.
        
        This method matches the PointEGenerator interface for compatibility.
        
        Args:
            input_stl: Path to input preparation STL file
            output_stl: Path to output crown STL file
            num_points: Ignored (kept for interface compatibility)
            
        Returns:
            Path to saved output file
        """
        # Generate crown
        temp_output = self.generate(input_stl)
        
        # Copy to final output location
        output_path = Path(output_stl)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        import shutil
        shutil.copy2(temp_output, output_path)
        
        logger.info(f"Crown saved to: {output_path}")
        return output_path

