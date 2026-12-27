"""Deterministic extraction of explicitly stated salary and application contacts.

Only parses fields visibly present in a listing description. It never infers a
currency, period, country code, employer email, or contact route from a domain.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit, parse_qs

_DIGIT_TRANSLATION = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

class _TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def _plain(text):
    text = html.unescape(str(text or "")).translate(_DIGIT_TRANSLATION)
    if "<" in text and ">" in text:
        parser = _TextOnly()
        try:
            parser.feed(text)
            text = " ".join(parser.parts)
        except Exception:
            pass
    return (text.replace("\u00a0", " ").replace("\u200f", " ").replace("\u200e", " ")
            .replace("٬", ",").replace("٫", "."))


_NUMBER = re.compile(r"(?<![\w])(?P<n>\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?P<scale>\s*[kKmM])?(?![\w])")
_RANGE = re.compile(r"(?<![\w])(?P<a>\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?P<sa>\s*[kKmM])?\s*(?:-|–|—|\bto\b|\bthrough\b|إلى|لـ)\s*(?P<b>\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?P<sb>\s*[kKmM])?(?![\w])", re.I)
_SALARY_CONTEXT = re.compile(r"\b(?:salary|salaries|compensation|remuneration|pay(?:\s+range)?|wage|earnings)\b|راتب|مرتبات|مرتب|الأجر|الاجر|الراتب", re.I)
_NON_OFFER_CONTEXT = re.compile(r"(?:salary\s+(?:expectation|expectations|requirement|requirements|desired)|expected\s+salary|desired\s+salary|salary\s+based\s+on|competitive\s+salary)", re.I)
_CURRENCY = re.compile(r"\b(?:EGP|USD|EUR|GBP|AED|SAR|QAR|KWD|BHD|JOD|OMR)\b|(?:جنيه(?:\s+مصري)?|ج\.م|دولار|يورو|درهم|ريال|دينار)|[$€£]", re.I)
_PERIODS = (
    ("hour", re.compile(r"\b(?:per\s+hour|hourly|/\s*hour|an\s+hour)\b|بالساعة|للساعة", re.I)),
    ("day", re.compile(r"\b(?:per\s+day|daily|/\s*day)\b|يومي(?:ا)?|لليوم", re.I)),
    ("week", re.compile(r"\b(?:per\s+week|weekly|/\s*week)\b|أسبوعي(?:ا)?", re.I)),
    ("month", re.compile(r"\b(?:per\s+month|monthly|/\s*month|a\s+month)\b|شهري(?:ا)?|بالشهر", re.I)),
    ("year", re.compile(r"\b(?:per\s+year|annually|annual|yearly|/\s*year|per\s+annum|p\.a\.)\b|سنوي(?:ا)?|بالسنة", re.I)),
)


def _amount(raw, scale=""):
    s = raw.strip().replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        tail = s.rsplit(",", 1)[-1]
        s = s.replace(",", ".") if len(tail) != 3 else s.replace(",", "")
    elif "." in s:
        tail = s.rsplit(".", 1)[-1]
        if len(tail) == 3:
            s = s.replace(".", "")
    try:
        val = float(s)
    except ValueError:
        return None
    sc = scale.strip().lower()
    if sc == "k": val *= 1000
    elif sc == "m": val *= 1000000
    if val <= 0 or val > 1000000000:
        return None
    return int(val) if val.is_integer() else val


def _span_distance(a, b):
    if a.end() < b.start(): return b.start() - a.end()
    if b.end() < a.start(): return a.start() - b.end()
    return 0


def _nearest(matches, span, max_distance):
    found = [(_span_distance(m, span), m) for m in matches]
    found = [(d, m) for d, m in found if d <= max_distance]
    return min(found, key=lambda pair: pair[0])[1] if found else None


def extract_salary(description):
    """Return a schema-safe salary object only when an amount is near explicit pay evidence."""
    text = re.sub(r"\s+", " ", _plain(description)).strip()
    contexts = list(_SALARY_CONTEXT.finditer(text))
    currencies = list(_CURRENCY.finditer(text))
    periods = [(name, m) for name, pattern in _PERIODS for m in pattern.finditer(text)]
    def parse_currency(match):
        if not match: return None
        unit = match.group(0)
        upper = unit.upper()
        if upper in {"EGP", "USD", "EUR", "GBP", "AED", "SAR", "QAR", "KWD", "BHD", "JOD", "OMR"}:
            return upper
        return unit
    def result(amounts, evidence_span):
        cur = _nearest(currencies, evidence_span, 35)
        per = _nearest([m for _, m in periods], evidence_span, 60)
        period = next((name for name, m in periods if m is per), None)
        return {"salary_stated": True, "salary_min": amounts[0], "salary_max": amounts[-1],
                "salary_currency": parse_currency(cur), "salary_period": period, "salary_text": None}
    for match in _RANGE.finditer(text):
        ctx = _nearest(contexts, match, 100)
        cur = _nearest(currencies, match, 35)
        per = _nearest([m for _, m in periods], match, 60)
        around = text[max(0, match.start() - 100):min(len(text), match.end() + 100)]
        if _NON_OFFER_CONTEXT.search(around):
            continue
        a_scale = match.group("sa") or match.group("sb") or ""
        b_scale = match.group("sb") or match.group("sa") or ""
        a = _amount(match.group("a"), a_scale)
        b = _amount(match.group("b"), b_scale)
        if a is None or b is None:
            continue
        explicit_pay = bool(ctx and (cur or per or max(a, b) >= 100 or a_scale or b_scale))
        unit_period = bool(cur and per)
        if explicit_pay or unit_period:
            return result([min(a, b), max(a, b)], match)
    for match in _NUMBER.finditer(text):
        nearby = text[match.start():min(len(text), match.end() + 8)]
        if re.match(r"401\s*(?:\(\s*k\s*\)|k)(?![A-Za-z0-9])", nearby, re.I):
            continue
        ctx = _nearest(contexts, match, 80)
        cur = _nearest(currencies, match, 25)
        per = _nearest([m for _, m in periods], match, 50)
        around = text[max(0, match.start() - 100):min(len(text), match.end() + 100)]
        if _NON_OFFER_CONTEXT.search(around):
            continue
        amount = _amount(match.group("n"), match.group("scale") or "")
        if amount is None:
            continue
        explicit_pay = bool(ctx and (cur or per or amount >= 100 or match.group("scale")))
        unit_period = bool(cur and per)
        if explicit_pay or unit_period:
            return result([amount, amount], match)
    return {"salary_stated": False, "salary_min": None, "salary_max": None,
            "salary_currency": None, "salary_period": None, "salary_text": None}


_EMAIL_CUE = re.compile(r"\b(?:apply|application|contact|email|e-mail|send|resume|cv|recruit(?:er|ment)?|talent|hiring|candidate|reach\s+out|phone|telephone|whatsapp)\b|تقديم|للتقديم|للتواصل|بريد|إيميل|ايميل|ارسل|إرسال|واتساب|اتصل|تواصل", re.I)
_EMAIL = re.compile(r"(?<![\w.+-])([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})(?![\w.-])", re.I)
_URL = re.compile(r"https?://[^\s<>\"']+", re.I)
_PHONE_CUE = re.compile(r"\b(?:phone|telephone|tel|mobile|call|contact|whatsapp|whats\s*app|apply|reach\s+out)\b|هاتف|موبايل|اتصل|تواصل|واتساب|للتقديم|للتواصل|رقم", re.I)
_PHONE = re.compile(r"(?<!\w)(?:\+\s*\d|00\s*\d|0\d)(?:[\d\s().-]{6,}\d)(?!\w)")


def _clean_url(raw):
    return raw.rstrip(".,;:!?)]}>")


def _phone_value(raw):
    raw = raw.strip()
    digits = re.sub(r"\D", "", raw)
    if not 10 <= len(digits) <= 15:
        return None, None
    if raw.startswith("+"):
        value = "+" + digits
    elif raw.lstrip().startswith("00"):
        value = "+" + digits[2:]
    else:
        value = digits
    return value, digits


def extract_contacts(description):
    """Return explicit contact routes found in the listing's own text only."""
    text = _plain(description)
    contacts = []
    seen = set()
    def add(kind, value, href=None):
        key = (kind, value.lower())
        if value and key not in seen:
            seen.add(key)
            contacts.append({"type": kind, "value": value, "href": href})

    for email_match in _EMAIL.finditer(text):
        around = text[max(0, email_match.start() - 160):min(len(text), email_match.end() + 160)]
        if _EMAIL_CUE.search(around):
            email = email_match.group(1)
            add("email", email, "mailto:" + email)

    for match in _URL.finditer(text):
        url = _clean_url(match.group(0))
        around = text[max(0, match.start() - 160):min(len(text), match.end() + 160)]
        try:
            parts = urlsplit(url)
            host = (parts.hostname or "").lower()
            if host in {"www.linkedin.com", "linkedin.com"} and parts.path.startswith(("/in/", "/pub/")) and _EMAIL_CUE.search(around):
                clean = "https://www.linkedin.com" + parts.path
                add("linkedin", clean, clean)
            elif host == "wa.me":
                digits = re.sub(r"\D", "", parts.path)
                if 10 <= len(digits) <= 15:
                    clean = "https://wa.me/" + digits
                    add("whatsapp", digits, clean)
            elif host == "api.whatsapp.com" and parts.path.rstrip("/").endswith("send"):
                digits = re.sub(r"\D", "", (parse_qs(parts.query).get("phone") or [""])[0])
                if 10 <= len(digits) <= 15:
                    clean = "https://wa.me/" + digits
                    add("whatsapp", digits, clean)
        except Exception:
            continue

    for line in text.splitlines():
        if not _PHONE_CUE.search(line):
            continue
        for match in _PHONE.finditer(line):
            value, digits = _phone_value(match.group(0))
            if not value:
                continue
            is_whatsapp = bool(re.search(r"whatsapp|whats\s*app|واتساب", line, re.I))
            if is_whatsapp:
                # A wa.me route requires a country prefix actually present in the ad.
                if value.startswith("+"):
                    add("whatsapp", digits, "https://wa.me/" + digits)
                else:
                    add("whatsapp", value, None)
            else:
                add("phone", value, "tel:" + value)
    return contacts


def extract_job_metadata(description):
    return {**extract_salary(description), "application_contacts": extract_contacts(description)}
