"""Non-destructive Unicode and line-ending normalisation for lyrics text."""

from __future__ import annotations

import unicodedata


NORMALIZATION_VERSION = "1.0"


def normalise_text(text: str) -> str:
    """Normalise to NFC while retaining diacritics, case, spelling and line breaks.

    NFC is intentional: unlike ASCII folding or NFKD-stripping, it preserves
    distinctions such as Yoruba tonal marks and Igbo underdots.
    """
    normalised = unicodedata.normalize("NFC", text.removeprefix("\ufeff"))
    normalised = normalised.replace("\r\n", "\n").replace("\r", "\n")
    # Remove invisible separators which should not be lexical content. Joiners
    # are retained because they can be meaningful in other writing systems.
    return normalised.replace("\u200b", "").replace("\ufeff", "")
