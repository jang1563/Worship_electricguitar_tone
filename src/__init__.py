"""
Worship Electric Guitar Tone Assistant

YouTube URL + Guitar Model -> POD Go Tone Setting Recommendations

Public API for the worship electric guitar tone analysis and recommendation system.
"""

# --- Core: Tone Templates (lightweight, no heavy deps) ---
from .tone_templates import (
    GuitarType,
    WorshipStyle,
    ToneTemplate,
    EffectBlock,
    SnapshotConfig,
)

# --- Core: Error Messages (lightweight, no heavy deps) ---
from .errors import ErrorMessages, format_error

# --- Core: Description Parser (lightweight, no heavy deps) ---
from .description_parser import (
    ConfidenceLevel,
    ParsedCredits,
)

# --- Core: Confidence Scorer (lightweight, no heavy deps) ---
from .confidence_scorer import (
    calculate_confidence,
    ConfidenceBreakdown,
)

# --- Core: Configuration (lightweight, no heavy deps) ---
from .config import (
    AudioConfig,
    AUDIO_CONFIG,
    FREQ_BANDS,
    EQ_TARGET_RATIOS,
    LLMDefaults,
    LLM_DEFAULTS,
    DEFAULT_LLM_MODELS,
    AMP_CHARACTER_TO_POD_GO_AMPS,
    AMP_CHARACTER_TO_POD_GO_CABS,
    DEFAULT_AMP_MODEL,
    DEFAULT_CAB_MODEL,
    HLX_CONSTANTS,
    GUITAR_MODEL_KEYWORDS,
)

# --- Core: Feature Flags (lightweight, no heavy deps) ---
from .features import (
    detect_features,
    FeatureFlags,
)

# --- Core: Tone Assistant (lightweight, no heavy deps) ---
from .tone_assistant import (
    ToneRecommendation,
    generate_tone_recommendation,
    detect_guitar_type,
)

# --- Optional: Audio Analysis (requires librosa, numpy) ---
# These are wrapped in try/except because they depend on heavy
# third-party libraries (librosa, numpy, scipy) that may not be installed.
try:
    from .audio_analyzer import (
        AudioAnalyzer,
        ToneCharacteristics,
        GainLevel,
        AmpCharacter,
    )
    AUDIO_ANALYSIS_AVAILABLE = True
except ImportError:
    AudioAnalyzer = None  # type: ignore[assignment,misc]
    ToneCharacteristics = None  # type: ignore[assignment,misc]
    GainLevel = None  # type: ignore[assignment,misc]
    AmpCharacter = None  # type: ignore[assignment,misc]
    AUDIO_ANALYSIS_AVAILABLE = False


__all__ = [
    # Tone Templates
    "GuitarType",
    "WorshipStyle",
    "ToneTemplate",
    "EffectBlock",
    "SnapshotConfig",
    # Error Messages
    "ErrorMessages",
    "format_error",
    # Description Parser
    "ConfidenceLevel",
    "ParsedCredits",
    # Confidence Scorer
    "calculate_confidence",
    "ConfidenceBreakdown",
    # Configuration
    "AudioConfig",
    "AUDIO_CONFIG",
    "FREQ_BANDS",
    "EQ_TARGET_RATIOS",
    "LLMDefaults",
    "LLM_DEFAULTS",
    "DEFAULT_LLM_MODELS",
    "AMP_CHARACTER_TO_POD_GO_AMPS",
    "AMP_CHARACTER_TO_POD_GO_CABS",
    "DEFAULT_AMP_MODEL",
    "DEFAULT_CAB_MODEL",
    "HLX_CONSTANTS",
    "GUITAR_MODEL_KEYWORDS",
    # Feature Flags
    "detect_features",
    "FeatureFlags",
    # Tone Assistant
    "ToneRecommendation",
    "generate_tone_recommendation",
    "detect_guitar_type",
    # Audio Analysis (optional - may be None if deps missing)
    "AudioAnalyzer",
    "ToneCharacteristics",
    "GainLevel",
    "AmpCharacter",
    "AUDIO_ANALYSIS_AVAILABLE",
]
