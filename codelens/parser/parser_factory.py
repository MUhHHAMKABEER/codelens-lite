"""Factory that picks the right parser for a language (Factory pattern)."""

from codelens.parser.python_parser import PythonParser


class UnsupportedLanguageError(ValueError):
    """Raised when no parser exists for the requested language."""


class ParserFactory:
    """Creates CodeParser objects so callers never name a concrete class."""

    _parsers = {"python": PythonParser}

    @classmethod
    def register(cls, language, parser_class):
        """Add a parser for a new language (e.g. Java) without changing callers."""
        cls._parsers[language.lower()] = parser_class

    @classmethod
    def languages(cls):
        """Names of all supported languages."""
        return sorted(cls._parsers)

    @classmethod
    def create(cls, language="python", **options):
        """Return a new parser for the language."""
        try:
            parser_class = cls._parsers[language.lower()]
        except KeyError as error:
            raise UnsupportedLanguageError(
                f"No parser for '{language}'. Supported: {', '.join(cls.languages())}"
            ) from error
        return parser_class(**options)
