"""Interface language: Chinese if that is the Mac's first language, otherwise English."""
import os


def _is_chinese() -> bool:
    if lang := os.environ.get("MT_LANG"):  # for testing: MT_LANG=zh or MT_LANG=en
        return lang.startswith("zh")
    from Foundation import NSLocale
    preferred = NSLocale.preferredLanguages()
    return bool(preferred) and str(preferred[0]).startswith("zh")


CHINESE = _is_chinese()


def tr(english: str, chinese: str) -> str:
    return chinese if CHINESE else english
