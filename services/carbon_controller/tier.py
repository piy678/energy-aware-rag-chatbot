import os

STANDARD = "standard"
LIGHT = "light"

# Assumption, to be tuned: from this intensity (gCO2e/kWh) on, the grid counts as dirty.
HIGH_INTENSITY = float(os.getenv("CARBON_HIGH_INTENSITY", "300"))

# Model names are placeholders until the team decides on the Ollama models.
TIER_SETTINGS = {
    STANDARD: {"model": os.getenv("MODEL_STANDARD", "standard-model"), "max_tokens": 512},
    LIGHT: {"model": os.getenv("MODEL_LIGHT", "light-model"), "max_tokens": 200},
}


def choose_tier(intensity, threshold=HIGH_INTENSITY):
    """Model tier for the current grid. No signal means the standard tier (ADR-010)."""
    if intensity is None:
        return STANDARD
    return LIGHT if intensity >= threshold else STANDARD