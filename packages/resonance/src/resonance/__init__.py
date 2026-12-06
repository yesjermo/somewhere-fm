"""Resonance: explainable music-taste similarity and reciprocal recommendation."""

from resonance.config import ResonanceConfig
from resonance.engine import Eligibility, Recommendation, Resonance

__all__ = ["Eligibility", "Recommendation", "Resonance", "ResonanceConfig"]
__version__ = "0.1.0"
