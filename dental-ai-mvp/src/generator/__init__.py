"""
AI Generator module for coarse mesh generation.

Supports both Point-E (legacy) and TripoSR-based CrownAgent.
"""

from .triposr_agent import CrownAgent

# Keep PointEGenerator available for backward compatibility
try:
    from .pointe_wrapper import PointEGenerator
    __all__ = ["CrownAgent", "PointEGenerator"]
except ImportError:
    __all__ = ["CrownAgent"]
