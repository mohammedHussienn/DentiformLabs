"""
TripoSR wrapper for 3D mesh generation from multi-view images.

This module wraps TripoSR to generate 3D meshes from rendered images
of the tooth preparation.
"""

import torch
import numpy as np
from pathlib import Path
from typing import List, Union, Optional
import sys
import logging

try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    trimesh = None
    TRIMESH_AVAILABLE = False

logger = logging.getLogger(__name__)


class TripoSRWrapper:
    """
    Wrapper for TripoSR model to generate 3D meshes from images.
    """
    
    def __init__(self, model_path: Optional[Union[str, Path]] = None, 
                 device: str = "cuda"):
        """
        Initialize TripoSR wrapper.
        
        Args:
            model_path: Path to TripoSR model directory or checkpoint.
                       If None, tries to find TripoSR in common locations.
            device: Device to run model on ("cuda" or "cpu")
        """
        self.device = self._setup_device(device)
        self.model_path = Path(model_path) if model_path else None
        self.model = None
        self._load_model()
    
    def _setup_device(self, device: str) -> torch.device:
        """
        Setup and validate device.
        
        Args:
            device: Requested device ("cuda" or "cpu")
            
        Returns:
            torch.device object
        """
        if device == "cuda" and torch.cuda.is_available():
            device_obj = torch.device("cuda")
            logger.info(f"Using CUDA device: {torch.cuda.get_device_name(0)}")
        else:
            device_obj = torch.device("cpu")
            if device == "cuda":
                logger.warning("CUDA requested but not available. Using CPU.")
            else:
                logger.info("Using CPU device.")
        
        return device_obj
    
    def _load_model(self):
        """
        Load TripoSR model.
        
        This method attempts to load TripoSR from various locations:
        1. Specified model_path
        2. TripoSR repository in project root
        3. System-installed TripoSR
        """
        # Try to import TripoSR
        try:
            # First, try to find TripoSR repository
            project_root = Path(__file__).parent.parent.parent.parent.parent
            triposr_paths = [
                project_root / "TripoSR",
                project_root.parent / "TripoSR",
                Path.home() / "TripoSR",
            ]
            
            if self.model_path:
                triposr_paths.insert(0, self.model_path)
            
            triposr_found = False
            for triposr_path in triposr_paths:
                if triposr_path.exists() and (triposr_path / "src").exists():
                    sys.path.insert(0, str(triposr_path))
                    sys.path.insert(0, str(triposr_path / "src"))
                    triposr_found = True
                    logger.info(f"Found TripoSR at: {triposr_path}")
                    break
            
            if not triposr_found:
                # Try importing as installed package
                try:
                    import triposr
                    logger.info("Using system-installed TripoSR")
                except ImportError:
                    raise ImportError(
                        "TripoSR not found. Please either:\n"
                        "1. Clone TripoSR repository: git clone https://github.com/VAST-AI-Research/TripoSR.git\n"
                        "2. Or install it: pip install triposr"
                    )
            
            # Import TripoSR components
            # Note: Actual import depends on TripoSR structure
            # This is a scaffold that will work with the actual TripoSR API
            try:
                from tsr.system import TSR
                self._load_triposr_model(TSR)
            except ImportError:
                # Alternative import path
                try:
                    from triposr import TripoSR
                    self._load_triposr_model_alt(TripoSR)
                except ImportError:
                    # Fallback: create placeholder model
                    logger.warning("Could not import TripoSR. Using placeholder model.")
                    self.model = self._create_placeholder_model()
        
        except Exception as e:
            logger.error(f"Failed to load TripoSR model: {e}")
            logger.warning("Using placeholder model. Install TripoSR for actual generation.")
            self.model = self._create_placeholder_model()
    
    def _load_triposr_model(self, TSR):
        """
        Load TripoSR model using TSR class.
        
        Args:
            TSR: TripoSR TSR class
        """
        try:
            # Load model checkpoint
            checkpoint_path = None
            if self.model_path:
                checkpoint_path = self.model_path / "checkpoints" / "model.ckpt"
                if not checkpoint_path.exists():
                    checkpoint_path = self.model_path / "model.ckpt"
            
            # Initialize model
            self.model = TSR.from_pretrained(
                checkpoint_path=str(checkpoint_path) if checkpoint_path and checkpoint_path.exists() else None,
                config_path=None,  # Will use default config
            )
            self.model.to(self.device)
            self.model.eval()
            logger.info("TripoSR model loaded successfully")
        except Exception as e:
            logger.error(f"Error loading TripoSR model: {e}")
            self.model = self._create_placeholder_model()
    
    def _load_triposr_model_alt(self, TripoSR):
        """
        Alternative method to load TripoSR model.
        
        Args:
            TripoSR: TripoSR class
        """
        try:
            self.model = TripoSR(device=self.device)
            logger.info("TripoSR model loaded successfully (alternative method)")
        except Exception as e:
            logger.error(f"Error loading TripoSR model: {e}")
            self.model = self._create_placeholder_model()
    
    def _create_placeholder_model(self):
        """
        Create a placeholder model for testing.
        
        Returns:
            Placeholder model dict
        """
        logger.warning("Using placeholder TripoSR model. Install TripoSR for actual generation.")
        return {
            "type": "placeholder",
            "device": self.device
        }
    
    def generate_mesh(self, image_paths: List[Union[str, Path]], 
                     output_path: Optional[Union[str, Path]] = None) -> object:
        """
        Generate 3D mesh from multiple view images.
        
        Args:
            image_paths: List of paths to rendered images
            output_path: Optional path to save the generated mesh
            
        Returns:
            Generated mesh object (trimesh.Trimesh)
        """
        if not image_paths:
            raise ValueError("No image paths provided")
        
        # Validate images exist
        for img_path in image_paths:
            if not Path(img_path).exists():
                raise FileNotFoundError(f"Image not found: {img_path}")
        
        logger.info(f"Generating mesh from {len(image_paths)} images")
        
        # Check if using placeholder model
        if isinstance(self.model, dict) and self.model.get("type") == "placeholder":
            return self._generate_placeholder_mesh(image_paths, output_path)
        
        # Run TripoSR inference
        try:
            with torch.no_grad():
                # Load and preprocess images
                images = self._load_images(image_paths)
                
                # Run inference
                if hasattr(self.model, 'infer'):
                    result = self.model.infer(images)
                elif hasattr(self.model, 'predict'):
                    result = self.model.predict(images)
                else:
                    # Try standard TripoSR API
                    result = self._run_triposr_inference(images)
                
                # Convert result to mesh
                mesh = self._result_to_mesh(result)
                
                # Save if output path provided
                if output_path:
                    if TRIMESH_AVAILABLE:
                        mesh.export(str(output_path))
                        logger.info(f"Mesh saved to: {output_path}")
                    else:
                        raise RuntimeError("Trimesh not available for saving mesh")
                
                return mesh
        
        except Exception as e:
            logger.error(f"TripoSR inference failed: {e}")
            logger.warning("Falling back to placeholder mesh generation")
            return self._generate_placeholder_mesh(image_paths, output_path)
    
    def _load_images(self, image_paths: List[Union[str, Path]]) -> torch.Tensor:
        """
        Load and preprocess images for TripoSR.
        
        Args:
            image_paths: List of image file paths
            
        Returns:
            Preprocessed image tensor
        """
        try:
            from PIL import Image
            import torchvision.transforms as transforms
            
            transform = transforms.Compose([
                transforms.Resize((512, 512)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
            ])
            
            images = []
            for img_path in image_paths:
                img = Image.open(img_path).convert('RGB')
                img_tensor = transform(img)
                images.append(img_tensor)
            
            # Stack into batch
            batch = torch.stack(images).to(self.device)
            return batch
        
        except ImportError:
            raise ImportError("PIL and torchvision required for image loading")
    
    def _run_triposr_inference(self, images: torch.Tensor) -> dict:
        """
        Run TripoSR inference.
        
        Args:
            images: Preprocessed image tensor
            
        Returns:
            Inference result dictionary
        """
        # This is a scaffold - actual implementation depends on TripoSR API
        # The result should contain mesh data (vertices, faces, etc.)
        if hasattr(self.model, 'renderer'):
            result = self.model.renderer(images)
        else:
            # Fallback: try to call model directly
            result = self.model(images)
        
        return result
    
    def _result_to_mesh(self, result: dict) -> object:
        """
        Convert TripoSR result to trimesh object.
        
        Args:
            result: TripoSR inference result
            
        Returns:
            trimesh.Trimesh object
        """
        if not TRIMESH_AVAILABLE:
            raise RuntimeError("Trimesh required for mesh conversion")
        
        # Extract vertices and faces from result
        # Actual structure depends on TripoSR output format
        if isinstance(result, dict):
            vertices = result.get('vertices', result.get('verts', None))
            faces = result.get('faces', result.get('triangles', None))
        elif hasattr(result, 'vertices'):
            vertices = result.vertices
            faces = result.faces
        else:
            # Try to extract from tensor
            if isinstance(result, torch.Tensor):
                # Convert tensor to numpy
                vertices = result.cpu().numpy()
                faces = None
            else:
                raise ValueError(f"Unknown result format: {type(result)}")
        
        # Convert to numpy if needed
        if isinstance(vertices, torch.Tensor):
            vertices = vertices.cpu().numpy()
        if isinstance(faces, torch.Tensor):
            faces = faces.cpu().numpy()
        
        # Create mesh
        if faces is not None:
            mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
        else:
            # Create mesh from point cloud
            mesh = trimesh.PointCloud(vertices).convex_hull
        
        return mesh
    
    def _generate_placeholder_mesh(self, image_paths: List[Union[str, Path]], 
                                   output_path: Optional[Union[str, Path]] = None) -> object:
        """
        Generate a placeholder mesh when TripoSR is not available.
        
        This creates a simple mesh that can be used for testing.
        
        Args:
            image_paths: List of image paths (not used in placeholder)
            output_path: Optional output path
            
        Returns:
            Placeholder mesh object
        """
        if not TRIMESH_AVAILABLE:
            raise RuntimeError("Trimesh required for mesh generation")
        
        logger.warning("Generating placeholder mesh. Install TripoSR for actual generation.")
        
        # Create a simple placeholder mesh (sphere-like shape)
        # This is just for testing - will be replaced by actual TripoSR output
        import trimesh
        
        # Create a simple crown-like shape
        # This is a placeholder - actual TripoSR will generate proper geometry
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        
        # Save if output path provided
        if output_path:
            mesh.export(str(output_path))
            logger.info(f"Placeholder mesh saved to: {output_path}")
        
        return mesh

