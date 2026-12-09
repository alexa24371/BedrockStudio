from pathlib import Path

class Translator:
    SUPPORTED_LANGUAGES: tuple[tuple[str, str], ...] = (
        ("en_US", "language.english"),
        ("zh_TW", "language.zh_TW"),
    )

    def __init__(self, language: str = "en_US",
                 translation_dir: Path | None = None) -> None:
        self.language = language
        self.translation_dir = Path(translation_dir or Path(__file__).resolve().parent.parent / "assets" / "translations")
        self.translations: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        values = self._read_language("en_US")
        if self.language != "en_US":
            values.update(self._read_language(self.language))
        self.translations = values

    def _read_language(self, language: str) -> dict[str, str]:
        path = self.translation_dir / f"{language}.lang"
        if not path.exists():
            return {}
        values: dict[str, str] = {}
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        return values

    def set_language(self, language: str) -> None:
        if language not in {code for code, _ in self.SUPPORTED_LANGUAGES}:
            raise ValueError(f"Unsupported language: {language}")
        self.language = language
        self.load()

    def text(self, key: str, **values: str) -> str:
        result: str = self.translations.get(key, key)
        try:
            return result.format(**values)
        except (KeyError, ValueError):
            return result
