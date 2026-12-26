"""Location-description guard for the Egypt-only jobs ingest pipeline."""
from pathlib import Path
import json
import re
import unicodedata

_COUNTRY_PATH = Path(__file__).with_name("non_egypt_country_terms.json")
COUNTRY_TERMS = tuple(json.loads(_COUNTRY_PATH.read_text(encoding="utf-8")))

# Common forms used by job listings that are absent from the ISO country-name table.
ALIAS_TERMS = (
    "US", "U.S.", "U.S.A.", "USA", "United States", "United States of America",
    "United Stated", "America", "UK", "U.K.", "Britain", "Great Britain",
    "England", "Scotland", "Wales", "Northern Ireland", "UAE", "U.A.E.",
    "Emirates", "South Korea", "Korea, South", "North Korea", "Korea, North",
    "Russia", "Russian Federation", "Iran", "Syria", "Turkey", "Türkiye",
    "Czech Republic", "Ivory Coast", "Cote d'Ivoire", "Côte d'Ivoire",
    "Myanmar", "Burma", "Vietnam", "Viet Nam", "Moldova", "North Macedonia",
    "DR Congo", "Democratic Republic of the Congo", "Republic of the Congo",
)

# Explicit non-Egypt cities and regions also block a listing when copied into its
# description instead of a structured country field.
PLACE_TERMS = (
    "Dubai", "Abu Dhabi", "Riyadh", "Jeddah", "Beirut", "Doha", "Kuwait City",
    "Amman", "Muscat", "Manama", "New Jersey", "Fair Lawn", "Beijing", "Shanghai",
    "Delhi", "Mumbai", "London", "Paris", "Berlin", "Toronto", "Sydney",
)

_ARABIC_PLACE_TERMS = (
    "الإمارات", "الامارات", "دبي", "أبو ظبي", "ابوظبي", "لبنان", "بيروت",
    "السعودية", "الرياض", "جدة", "قطر", "الدوحة", "الكويت", "الأردن", "الاردن",
    "عمان", "البحرين", "المنامة", "الولايات المتحدة", "أمريكا", "امريكا",
    "بريطانيا", "إنجلترا", "انجلترا", "الهند", "باكستان", "الصين", "كندا",
    "أستراليا", "استراليا", "تركيا", "ألمانيا", "المانيا", "فرنسا", "العراق",
    "سوريا", "سورية", "اليمن", "السودان", "ليبيا", "المغرب", "تونس",
)

_RELOCATION_REQUIRED = re.compile(
    r"\brelocat\w*\b(?:\W+\w+){0,8}\W+\b(?:required|mandatory|must|necessary|need|expected|willing)\b"
    r"|\b(?:must|required|mandatory|need|needs|expected|willing)\b(?:\W+\w+){0,8}\W+\brelocat\w*\b"
)
_RELOCATION_NEGATED = re.compile(
    r"\brelocat\w*\b(?:\W+\w+){0,5}\W+\b(?:not|never)\b(?:\W+\w+){0,3}\W+\b(?:required|mandatory|necessary|needed)\b"
    r"|\bno\b(?:\W+\w+){0,3}\W+\brelocat\w*\b(?:\W+\w+){0,5}\W+\b(?:required|mandatory|necessary|needed)\b"
)
_WORK_AUTH_OUTSIDE_EGYPT = re.compile(
    r"\b(?:work authorization|work authorisation|work permit|right to work)\b.{0,80}\b(?:outside egypt|abroad)\b"
)


def _normalize(value):
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _contains_english_term(text, term):
    normalized_term = _normalize(term)
    if not normalized_term:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(normalized_term) + r"(?![a-z0-9])", text) is not None


def description_block_reason(description):
    """Return a rejection reason when the fetched description contradicts Egypt-only location."""
    raw = str(description or "")
    if not raw.strip():
        return None
    normalized = _normalize(raw)
    for term in COUNTRY_TERMS + ALIAS_TERMS + PLACE_TERMS:
        if _contains_english_term(normalized, term):
            return "listing description names a non-Egypt country or location"
    lower_raw = raw.lower()
    if any(term in lower_raw for term in _ARABIC_PLACE_TERMS):
        return "listing description names a non-Egypt country or location"
    if _RELOCATION_NEGATED.search(normalized):
        return None
    if _RELOCATION_REQUIRED.search(normalized):
        return "listing description states a relocation requirement"
    if _WORK_AUTH_OUTSIDE_EGYPT.search(normalized):
        return "listing description requires work authorization outside Egypt"
    return None
