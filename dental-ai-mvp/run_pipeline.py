#!/usr/bin/env python
"""
CLI entry point for running the dental AI pipeline.

Usage:
    python run_pipeline.py --input <input_stl> [--output <output_stl>] [--config <config_path>]
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.pipeline.pipeline import main

if __name__ == "__main__":
    main()




