"""CoSDL Core Defense Engine.

Public API:
    from defense import analyze, DefenseConfig
    result = analyze(query, documents, config=None)
"""
from defense.pipeline import analyze
from defense.schemas import DefenseConfig

__all__ = ["analyze", "DefenseConfig"]
__version__ = "1.0.0"
