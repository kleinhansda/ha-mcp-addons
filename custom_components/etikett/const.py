"""Konstanten der Etikett-Integration."""

DOMAIN = "etikett"
MAC_PREFIX = "A4:93:40"
NAME_PREFIX = "T01"

HEAD_DOTS = 96
PRINT_DOTS = 88
DOTS_PER_MM = 8
MAX_LENGTH_MM = 300

DEFAULT_FONT = "plakat"
FALLBACK_FONT = "klassisch"
FONTS = {
    FALLBACK_FONT: "DejaVuSans-Bold.ttf",
    "schmal": "BarlowCondensed_600SemiBold.ttf",
    "rund": "Nunito_800ExtraBold.ttf",
    "serif": "Bitter_700Bold.ttf",
    "schreibmaschine": "CourierPrime_700Bold.ttf",
    "handschrift": "Caveat_700Bold.ttf",
    "plakat": "BebasNeue_400Regular.ttf",
}
