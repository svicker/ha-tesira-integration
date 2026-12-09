"""Constants for the Biamp Tesira integration."""

from __future__ import annotations

DOMAIN = "tesira"
DEFAULT_PORT = 23
DEFAULT_NAME = "Tesira"

MANUFACTURER = "Biamp"
MODEL = "Tesira Forté AVB TI"

CONFIG_VERSION = 4

# Throttle for volume writes: the last value within this window wins.
LEVEL_THROTTLE = 0.05

# Fallback when volume_up/down is used before the level is known.
FALLBACK_LEVEL_DB = -40.0
VOLUME_STEP_DB = 1.0

# Option keys
OPT_ZONES = "zones"
OPT_SOURCES = "sources"
OPT_MIN_DB = "min_db"
OPT_MAX_DB = "max_db"
OPT_MIC_MIN_DB = "mic_min_db"
OPT_MIC_MAX_DB = "mic_max_db"
OPT_EQ = "eq"
OPT_EQ_BANDS = "eq_bands"
OPT_EQ_MIN_DB = "eq_min_db"
OPT_EQ_MAX_DB = "eq_max_db"

DEFAULT_MIN_DB = -100.0
DEFAULT_MAX_DB = 12.0

# Allowed range for the microphone level of a gate (feedback protection).
DEFAULT_MIC_MIN_DB = -40.0
DEFAULT_MIC_MAX_DB = 12.0
# Default until 2.2.0; saved values equal to it are migrated to the new default.
OLD_DEFAULT_MIC_MAX_DB = 0.0

# TTP attributes
ATTR_LEVEL = "level"
ATTR_GAIN = "gain"
ATTR_MUTE = "mute"
ATTR_SOURCE_SELECTION = "sourceSelection"
ATTR_BYPASS = "bypass"
ATTR_DUCKING_LEVEL = "duckingLevel"
ATTR_NUM_INPUTS = "numInputs"
ATTR_INPUT_LABEL = "inputLabel"

# Level blocks (and gate level blocks) address channel 1.
LEVEL_INDEX = 1

# Default zones: key -> (name, router, level, gate, ducker). Keys are the
# unique_id suffixes of the existing entities and must never change. The gate
# is a level block with mute in front of the ducker's sense input.
DEFAULT_ZONES: dict[str, tuple[str, str | None, str, str | None, str | None]] = {
    "klubraum": (
        "Klubraum",
        "SourceRouterKlubRaum",
        "LevelKlubRaum",
        "MicGateKlub",
        "DuckerKlubRaum",
    ),
    "saal": ("Saal", "SourceRouterSaal", "LevelSaal", "MicGateSaal", "DuckerSaal"),
    "ela_saal": ("ELA Saal", None, "LevelELASaal", None, None),
    "ela_kk_stand": (
        "ELA KK-Stand",
        "SourceRouterKKStand",
        "LevelELAKKStand",
        "MicGateKKStand",
        "DuckerELAKKStand",
    ),
    "ela_theke": (
        "ELA Theke",
        "SourceRouterTheke",
        "LevelELATheke",
        "MicGateELATheke",
        "DuckerELATheke",
    ),
    "ela_aussen": (
        "ELA Außen",
        "SourceRouterAussen",
        "LevelELAAussen",
        "MicGateELAAussen",
        "DuckerELAAussen",
    ),
    "ela_aussen_sitzen": (
        "ELA Außen Sitzen",
        "SourceRouterAussen",
        "LevelELAAussenSitzen",
        "MicGateELAAussenSitz",
        "DuckerELAAussenSitz",
    ),
    "ela_toilette": (
        "ELA Toilette",
        "SourceRouterToiletteFlur",
        "LevelELAToilette",
        "MicGateELAToilette",
        "DuckerELAToilette",
    ),
    "ela_flur": (
        "ELA Flur",
        "SourceRouterToiletteFlur",
        "LevelELAFlur",
        "MicGateELAFlur",
        "DuckerELAFlur",
    ),
}

# Microphone EQ (parametric EQ block per microphone group). Only the gain of
# three bands is controlled. Group key -> (name, default instance tag); an empty
# tag means: no entities. Keys are unique_id/entity_id parts, never change them.
DEFAULT_EQ_GROUPS: dict[str, tuple[str, str]] = {
    "mikrofon_1": ("Mikrofon 1", "EQMic1"),
    "mikrofon_2": ("Mikrofon 2", "EQMic2"),
    "aussen": ("Außen", ""),
}
# Role (also the entity id part) -> (entity name part, default band number).
EQ_ROLES: dict[str, tuple[str, int]] = {
    "tiefen": ("Tiefen", 2),
    "praesenz": ("Präsenz", 3),
    "hoehen": ("Höhen", 4),
}
EQ_BAND_COUNT = 5
DEFAULT_EQ_MIN_DB = -10.0
DEFAULT_EQ_MAX_DB = 10.0
# Hard limit of the Tesira EQ block: HA never goes beyond it, whatever is configured.
EQ_HARD_MIN_DB = -12.0
EQ_HARD_MAX_DB = 12.0

# Renamed in the Tesira project; migrated once in saved options.
OLD_DUCKER_AUSSEN_SITZEN = "DuckerELAAussenSitzen"

# Suggested source list for every router (index 0 = no source).
DEFAULT_SOURCES: dict[int, str] = {
    0: "Aus",
    1: "Apple TV",
    2: "SAT TV",
    3: "Musik",
    4: "PC Theke",
}
