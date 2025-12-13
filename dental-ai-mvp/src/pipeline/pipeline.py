"""
Main pipeline orchestrator for dental AI restoration design.

Coordinates the complete workflow:
1. Load input STL
2. Run CrownAgent generator (TripoSR-based)
3. Validate with rules engine
4. Apply corrections
5. Run Blender refinement
6. Final validation
7. Save output STL
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional, Union
import yaml

from ..generator.triposr_agent import CrownAgent
from ..rules_engine.rule_validator import RuleValidator
from ..rules_engine.rule_corrector import RuleCorrector
from ..mesh.loader import load_mesh
from ..mesh.saver import save_mesh
from ..utils.logging_config import setup_logging


class DentalAIPipeline:
    """
    Main pipeline for processing dental restoration designs.
    """
    
    def __init__(self, config_path: Optional[Union[str, Path]] = None):
        """
        Initialize pipeline with configuration.
        
        Args:
            config_path: Path to config.yaml. If None, uses default path.
        """
        # Load configuration
        if config_path is None:
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "configs" / "config.yaml"
        
        self.config_path = Path(config_path)
        self.config = self._load_config()
        
        # Setup logging
        setup_logging(self.config.get("logging", {}))
        
        # Get paths from config (needed before initializing CrownAgent)
        blender_path = self.config.get("paths", {}).get("blender_executable", "blender")
        # Remove Python raw string prefix if present (from YAML parsing)
        if blender_path.startswith('r"') or blender_path.startswith("r'"):
            blender_path = blender_path[2:-1]  # Remove r" and closing quote
        self.blender_executable = Path(blender_path)
        # Try with .exe if original doesn't exist (Windows)
        if not self.blender_executable.exists() and not self.blender_executable.suffix:
            blender_exe = self.blender_executable.with_suffix('.exe')
            if blender_exe.exists():
                self.blender_executable = blender_exe
        self.blender_script = Path(__file__).parent.parent / "blender" / "refine_mesh.py"
        
        # Initialize components
        # Get TripoSR configuration
        triposr_config = self.config.get("triposr", {})
        self.generator = CrownAgent(
            blender_executable=self.blender_executable,
            triposr_model_path=triposr_config.get("model_path"),
            device=self.config.get("model", {}).get("device", "cuda"),
            render_resolution=triposr_config.get("render_resolution", 512),
            temp_dir=triposr_config.get("temp_dir")
        )
        self.validator = RuleValidator()
        self.corrector = RuleCorrector(
            config=self.config.get("correction", {})
        )
    
    def _load_config(self) -> Dict[str, Any]:
        """
        Load configuration from YAML file.
        
        Returns:
            Configuration dictionary
        """
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(self.config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        return config
    
    def run(self, input_stl: Union[str, Path], 
           output_stl: Optional[Union[str, Path]] = None,
           intermediate_dir: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        """
        Run complete pipeline on input STL.
        
        Args:
            input_stl: Path to input tooth prep STL file
            output_stl: Path to save final output STL. If None, auto-generates.
            intermediate_dir: Directory for intermediate files. If None, uses temp dir.
            
        Returns:
            Dictionary with pipeline results including:
            - status: "success" or "error"
            - output_stl: Path to output file
            - rule_report: Final validation report
            - intermediate_files: List of intermediate file paths
        """
        input_stl = Path(input_stl)
        if not input_stl.exists():
            raise FileNotFoundError(f"Input STL not found: {input_stl}")
        
        # Setup output paths
        if output_stl is None:
            output_dir = Path(self.config.get("paths", {}).get("output_dir", "data/outputs"))
            output_stl = output_dir / f"{input_stl.stem}_restoration.stl"
        else:
            output_stl = Path(output_stl)
        
        if intermediate_dir is None:
            intermediate_dir = output_stl.parent / "intermediate"
        else:
            intermediate_dir = Path(intermediate_dir)
        intermediate_dir.mkdir(parents=True, exist_ok=True)
        
        intermediate_files = []
        
        try:
            # Step 1: Load and validate input
            print(f"Loading input STL: {input_stl}")
            input_mesh = load_mesh(input_stl)
            
            # Step 2: Run CrownAgent generator (TripoSR-based)
            print("Running CrownAgent generator (TripoSR)...")
            coarse_stl = intermediate_dir / "coarse_generated.stl"
            self.generator.process_stl(input_stl, coarse_stl)
            intermediate_files.append(coarse_stl)
            
            # Step 3: Validate generated mesh
            print("Validating generated mesh...")
            validation_results = self.validator.validate(coarse_stl)
            print(f"Initial validation - Compliant: {validation_results['overall_compliant']}")
            
            # Step 4: Apply corrections if needed
            if not validation_results['overall_compliant']:
                print("Applying corrections...")
                corrected_stl = intermediate_dir / "corrected.stl"
                self.corrector.correct(coarse_stl, validation_results, corrected_stl)
                intermediate_files.append(corrected_stl)
                
                # Re-validate after correction
                validation_results = self.validator.validate(corrected_stl)
                print(f"Post-correction validation - Compliant: {validation_results['overall_compliant']}")
            else:
                corrected_stl = coarse_stl
            
            # Step 5: Run Blender refinement
            print("Running Blender refinement...")
            refined_stl = intermediate_dir / "refined.stl"
            self._run_blender_refinement(corrected_stl, refined_stl, input_stl)
            intermediate_files.append(refined_stl)
            
            # Step 6: Final validation
            print("Running final validation...")
            final_validation = self.validator.validate(refined_stl)
            print(f"Final validation - Compliant: {final_validation['overall_compliant']}")
            
            # Step 7: Save final output
            print(f"Saving final output: {output_stl}")
            refined_mesh = load_mesh(refined_stl)
            save_mesh(refined_mesh, output_stl)
            
            return {
                "status": "success",
                "output_stl": str(output_stl),
                "rule_report": final_validation,
                "intermediate_files": [str(f) for f in intermediate_files],
                "initial_compliant": validation_results['overall_compliant'],
                "final_compliant": final_validation['overall_compliant']
            }
        
        except Exception as e:
            print(f"Pipeline error: {e}")
            return {
                "status": "error",
                "error": str(e),
                "output_stl": None,
                "rule_report": None,
                "intermediate_files": [str(f) for f in intermediate_files]
            }
    
    def _run_blender_refinement(self, input_mesh: Path, output_mesh: Path, 
                               base_prep: Path) -> Path:
        """
        Run Blender headless script for mesh refinement.
        
        Args:
            input_mesh: Path to mesh to refine
            output_mesh: Path to save refined mesh
            base_prep: Path to base preparation STL for shrinkwrap
            
        Returns:
            Path to refined mesh
        """
        if not self.blender_executable.exists():
            raise FileNotFoundError(
                f"Blender executable not found: {self.blender_executable}. "
                f"Please update config.yaml with correct path."
            )
        
        if not self.blender_script.exists():
            raise FileNotFoundError(f"Blender script not found: {self.blender_script}")
        
        # Prepare Blender script arguments
        # Blender scripts receive arguments via sys.argv
        # We'll pass them as Python code to execute
        blender_args = [
            str(self.blender_executable),
            "--background",
            "--python", str(self.blender_script),
            "--",
            str(input_mesh),
            str(output_mesh),
            str(base_prep)
        ]
        
        try:
            result = subprocess.run(
                blender_args,
                capture_output=True,
                text=True,
                check=True
            )
            print(f"Blender refinement completed")
            if result.stdout:
                print(f"Blender output: {result.stdout}")
            if result.stderr:
                print(f"Blender stderr: {result.stderr}")
        except subprocess.CalledProcessError as e:
            print(f"Blender error (return code {e.returncode}):")
            if e.stdout:
                print(f"Blender stdout: {e.stdout}")
            if e.stderr:
                print(f"Blender stderr: {e.stderr}")
            raise RuntimeError(f"Blender refinement failed: {e.stderr or e.stdout}")
        
        return output_mesh


def main():
    """
    CLI entry point for running the pipeline from command line.
    
    Usage:
        python -m src.pipeline.pipeline --input <input_stl> [--output <output_stl>] [--config <config_path>]
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Dental AI Pipeline - Process tooth preparation STL to restoration STL"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to input tooth preparation STL file"
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Path to output restoration STL file (optional, auto-generated if not provided)"
    )
    parser.add_argument(
        "--config", "-c",
        default=None,
        help="Path to config.yaml file (optional, uses default if not provided)"
    )
    
    args = parser.parse_args()
    
    # Initialize and run pipeline
    try:
        pipeline = DentalAIPipeline(config_path=args.config)
        result = pipeline.run(
            input_stl=args.input,
            output_stl=args.output
        )
        
        if result["status"] == "success":
            print(f"\n✓ Pipeline completed successfully!")
            print(f"  Output: {result['output_stl']}")
            print(f"  Final compliance: {result['rule_report']['overall_compliant']}")
            sys.exit(0)
        else:
            print(f"\n✗ Pipeline failed: {result.get('error', 'Unknown error')}")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n✗ Pipeline error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
