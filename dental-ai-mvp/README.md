# Dental AI Pipeline MVP

A complete scaffold for a dental AI restoration design pipeline that processes tooth preparation STLs through AI generation, rule-based validation/correction, and Blender refinement to produce printable/millable restoration STLs.

## Project Structure

```
dental-ai-mvp/
├── configs/
│   └── config.yaml          # Configuration file
├── data/
│   ├── inputs/              # Input STL files
│   ├── outputs/             # Output STL files
│   ├── rules/
│   │   └── rules.json       # Validation rules
│   └── samples/             # Sample STL files for testing
├── src/
│   ├── generator/
│   │   └── pointe_wrapper.py    # Point-E AI generator wrapper
│   ├── rules_engine/
│   │   ├── rule_validator.py    # Rule validation
│   │   └── rule_corrector.py    # Rule-based corrections
│   ├── mesh/
│   │   ├── loader.py            # Mesh loading utilities
│   │   ├── saver.py             # Mesh saving utilities
│   │   └── ops.py               # Mesh operations
│   ├── pipeline/
│   │   └── pipeline.py          # Main pipeline orchestrator
│   ├── blender/
│   │   └── refine_mesh.py       # Blender headless refinement script
│   ├── api/
│   │   └── server.py            # FastAPI REST server
│   └── utils/
│       └── logging_config.py    # Logging configuration
├── requirements.txt
└── README.md
```

## Installation

1. **Clone or navigate to the project directory:**
   ```powershell
   cd dental-ai-mvp
   ```

2. **Create a virtual environment (recommended):**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
   
   **Note:** If you encounter an error installing `open3d`, it's optional. The code works with `trimesh` alone. Open3D currently supports Python 3.8-3.11. For Python 3.12+, you can:
   - Skip Open3D (the pipeline will use trimesh only)
   - Or try installing via conda: `conda install -c open3d-admin open3d`

4. **Install Point-E (manual step):**
   ```powershell
   pip install git+https://github.com/openai/point-e
   ```

5. **Install Blender:**
   - Download and install Blender from https://www.blender.org/
   - Update the `blender_executable` path in `configs/config.yaml` to point to your Blender installation
   - Example: `C:/Program Files/Blender Foundation/Blender 4.0/blender.exe`

## Configuration

Edit `configs/config.yaml` to configure:

- **Model settings**: Device (CUDA/CPU), model paths
- **Paths**: Input/output directories, Blender executable
- **Validation thresholds**: Min/max thickness, margin tolerance, occlusion gaps
- **Correction parameters**: Smoothing passes, offset distances
- **Blender settings**: Shrinkwrap distance, smooth iterations
- **API settings**: Host, port, timeout

## Usage

### Running the Pipeline Directly

```python
from src.pipeline.pipeline import DentalAIPipeline

# Initialize pipeline
pipeline = DentalAIPipeline()

# Run on input STL
result = pipeline.run(
    input_stl="data/inputs/tooth_prep.stl",
    output_stl="data/outputs/restoration.stl"
)

print(f"Status: {result['status']}")
print(f"Output: {result['output_stl']}")
print(f"Compliant: {result['rule_report']['overall_compliant']}")
```

### Running via Command Line

Create a simple script `run_pipeline.py`:

```python
import sys
from pathlib import Path
from src.pipeline.pipeline import DentalAIPipeline

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_pipeline.py <input_stl> [output_stl]")
        sys.exit(1)
    
    input_stl = Path(sys.argv[1])
    output_stl = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    
    pipeline = DentalAIPipeline()
    result = pipeline.run(input_stl, output_stl)
    print(result)
```

Then run:
```powershell
python run_pipeline.py data/inputs/tooth_prep.stl
```

### Running Blender Script Headless

The Blender refinement script runs automatically as part of the pipeline, but you can also run it manually:

```powershell
blender --background --python src/blender/refine_mesh.py -- input.stl output.stl base_prep.stl
```

Where:
- `input.stl`: Mesh to refine
- `output.stl`: Refined output mesh
- `base_prep.stl`: Base preparation STL for shrinkwrap reference

### Running the API Server

Start the FastAPI server:

```powershell
python -m src.api.server
```

Or use uvicorn directly:

```powershell
uvicorn src.api.server:app --host 0.0.0.0 --port 8000
```

### Calling the API

**Using curl:**
```powershell
curl -X POST "http://localhost:8000/design" `
  -H "Content-Type: application/json" `
  -d '{\"input_stl\": \"data/inputs/tooth_prep.stl\"}'
```

**Using Python requests:**
```python
import requests

response = requests.post(
    "http://localhost:8000/design",
    json={"input_stl": "data/inputs/tooth_prep.stl"}
)

result = response.json()
print(result)
```

**Response format:**
```json
{
  "status": "success",
  "output_stl": "data/outputs/tooth_prep_restoration.stl",
  "rule_report": {
    "overall_compliant": true,
    "thickness": {...},
    "margin": {...},
    "occlusion": {...},
    "geometry": {...},
    "quality": {...}
  },
  "intermediate_files": [...]
}
```

## Testing with Sample STL

1. **Place your test STL file:**
   ```powershell
   # Copy your STL to the inputs directory
   Copy-Item "path/to/your/tooth_prep.stl" "data/inputs/"
   ```

2. **Run the pipeline:**
   ```python
   from src.pipeline.pipeline import DentalAIPipeline
   
   pipeline = DentalAIPipeline()
   result = pipeline.run("data/inputs/your_file.stl")
   ```

3. **Check the output:**
   - Final restoration: `data/outputs/your_file_restoration.stl`
   - Intermediate files: `data/outputs/intermediate/`

## Validation Rules

Edit `data/rules/rules.json` to customize validation rules:

- **Thickness rules**: Min/max thickness, regions to check
- **Margin rules**: Integrity tolerance, continuity requirements, undercut detection
- **Occlusion rules**: Min/max gap distances, contact point checking
- **Geometry rules**: Self-intersection checks, watertight requirements, angle limits
- **Quality rules**: Triangle quality thresholds, aspect ratio limits

## Pipeline Workflow

1. **Load Input STL**: Loads tooth preparation STL file
2. **Point-E Generation**: Converts to point cloud and generates coarse restoration mesh
3. **Initial Validation**: Checks generated mesh against rules
4. **Correction**: Applies fixes for non-compliant areas (smoothing, offset, etc.)
5. **Blender Refinement**: 
   - Shrinkwrap to base preparation
   - Smooth occlusion contacts
   - Final mesh cleanup
6. **Final Validation**: Re-validates refined mesh
7. **Save Output**: Exports final printable/millable STL

## Components

### Point-E Generator (`src/generator/pointe_wrapper.py`)
- Converts STL to point cloud
- Generates coarse mesh using Point-E (placeholder implementation)
- Handles model loading and mesh generation

### Rule Validator (`src/rules_engine/rule_validator.py`)
- Loads rules from JSON
- Validates thickness, margins, occlusion, geometry, quality
- Returns detailed compliance reports

### Rule Corrector (`src/rules_engine/rule_corrector.py`)
- Fixes self-intersections
- Smooths margins
- Adjusts thickness via offset
- Improves mesh quality

### Mesh Utilities (`src/mesh/`)
- **loader.py**: Load STL files (Trimesh/Open3D)
- **saver.py**: Save meshes to STL
- **ops.py**: Smoothing, decimation, voxelization, cleaning

### Blender Script (`src/blender/refine_mesh.py`)
- Headless Blender script for advanced refinement
- Shrinkwrap to base preparation
- Occlusion contact smoothing
- Mesh cleanup and export

## Notes

- This is a **scaffold/MVP** implementation - placeholder logic will be replaced with production code
- Point-E integration is stubbed - replace with actual model loading and inference
- Some validation checks use simplified heuristics - implement proper algorithms for production
- Blender script requires Blender to be installed and path configured correctly
- All code is runnable but uses placeholder implementations where noted

## Troubleshooting

**Blender not found:**
- Update `blender_executable` path in `configs/config.yaml`
- Ensure Blender is installed and accessible

**Point-E import errors:**
- Install Point-E: `pip install git+https://github.com/openai/point-e`
- Check CUDA availability if using GPU

**Mesh loading errors:**
- Ensure input STL files are valid
- Check that Trimesh or Open3D is installed correctly

**API connection errors:**
- Check that server is running on correct host/port
- Verify input file paths are accessible from server context

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

