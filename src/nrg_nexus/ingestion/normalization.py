import unicodedata

_CONTROLS = {code: None for code in range(32) if code not in (9, 10, 13)}


class TextNormalizer:
    @staticmethod
    def normalize(text: str) -> str:
        text = unicodedata.normalize("NFC", text)
        return (
            text.replace("\r\n", "\n").replace("\r", "\n").translate(_CONTROLS).strip()
        )
