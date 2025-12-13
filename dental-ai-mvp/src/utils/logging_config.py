"""
Logging configuration utilities.
"""

import logging
import sys
from pathlib import Path
from typing import Dict, Any, Optional


def setup_logging(config: Optional[Dict[str, Any]] = None):
    """
    Setup logging configuration for the pipeline.
    
    Args:
        config: Logging configuration dictionary with:
            - level: Log level (DEBUG, INFO, WARNING, ERROR)
            - log_file: Path to log file (optional)
    """
    if config is None:
        config = {}
    
    # Get log level
    level_str = config.get("level", "INFO").upper()
    level = getattr(logging, level_str, logging.INFO)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Remove existing handlers
    root_logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handler (if log file specified)
    log_file = config.get("log_file")
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    logging.info(f"Logging configured - Level: {level_str}")
