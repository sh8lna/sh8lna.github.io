"""Check new job sources and application routes before a public listing is built."""
import concurrent.futures
import datetime
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request

UA = 'Mozilla/5.0 (compatible; ShoghlnaSourceCheck/1.0)'
UNAVAILABLE = tuple(re.compile(pattern, re.I) for pattern in (
    r'\bthis job is no longer available\b',
    r'\bjob is no longer available\b',
    r'\bposition is no longer available\b',
    r'\bthis position is no longer available\b',
    r'\bjob has expired\b',
    r'\bposting has expired\b',
    r'\bno longer accepting applications\b',
    r'\bposition has been filled\b',
    r'\bjob is closed\b',
    r'\bposition is closed\b',
    r'لم تعد الوظيفة متاحة',
    r'الوظيفة لم تعد متاحة',
    r'لم يعد الإعلان متاح',
    r'انتهى التقديم',
    r'انتهت صلاحية الوظيفة',
))


def unavailable_reason(content):
    if isinstance(content, bytes):
        content = content.decode('utf-8', 'replace')
    text = html.unescape(str(content or '')).lower()
    if any(pattern.search(text) for pattern in UNAVAILABLE):
        return 'source says job is no longer available'
    return None


def check_http_url(url, timeout=5, max_bytes=2_000_000, expected_terms=(), preserve_apply_path=False, require_application_marker=False):
    """GET a public page, accepting only a successful response without expiry text."""
    original = urllib.parse.urlparse(str(url or '').strip())
    if original.scheme not in ('http', 'https') or not original.hostname:
        return False, 'not a valid HTTP(S) URL'
    request = urllib.request.Request(str(url), headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/json,*/*',
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            final_url = response.geturl()
            body = response.read(max_bytes)
    except urllib.error.HTTPError as exc:
        return False, 'HTTP %s' % exc.code
    except Exception as exc:
        return False, type(exc).__name__
    if status != 200:
        return False, 'HTTP %s' % status
    final = urllib.parse.urlparse(final_url)
    if final.scheme not in ('http', 'https') or not final.hostname:
        return False, 'redirected to an invalid URL'
    if preserve_apply_path and re.search(r'/apply(?:/|$)', original.path, re.I) and not re.search(r'/apply(?:/|$)', final.path, re.I):
        return False, 'apply route redirected away from its application page'
    reason = unavailable_reason(body)
    if reason:
        return False, reason
    text = html.unescape(body.decode('utf-8', 'replace')).casefold()
    normalized_text = re.sub(r'\s+', ' ', text)
    terms = [re.sub(r'\s+', ' ', html.unescape(str(term or '')).casefold()).strip() for term in expected_terms]
    terms = [term for term in terms if term]
    matched_identity = any(term in normalized_text for term in terms)
    has_form = bool(re.search(r'<form\b', text, re.I))
    if terms and not matched_identity and not (require_application_marker and has_form):
        return False, 'job title not present on source/application page'
    if require_application_marker and not matched_identity and not has_form:
        return False, 'application page did not expose a job title or application form'
    return True, 'HTTP 200'


def check_source_listing(url, expected_terms=(), timeout=5):
    """A source listing must be reachable and identify this job."""
    return check_http_url(url, timeout=timeout, expected_terms=expected_terms)


def check_oracle_apply_link(url, expected_terms=(), timeout=5):
    """Verify a current Oracle Recruiting Cloud requisition by its public API."""
    original = urllib.parse.urlparse(str(url or '').strip())
    if original.scheme not in ('http', 'https') or not original.hostname or not original.hostname.lower().endswith('.oraclecloud.com'):
        return False, 'not an Oracle Recruiting Cloud URL'
    request = urllib.request.Request(str(url), headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/json,*/*',
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.getcode() != 200:
                return False, 'HTTP %s' % response.getcode()
            final_url = response.geturl()
    except urllib.error.HTTPError as exc:
        return False, 'HTTP %s' % exc.code
    except Exception as exc:
        return False, type(exc).__name__
    final = urllib.parse.urlparse(final_url)
    if final.hostname != original.hostname:
        return False, 'application route changed host'
    match = re.search(r'/sites/([^/]+)/job/(\d+)/apply(?:/|$)', final.path, re.I)
    if not match:
        return False, 'application route did not resolve to a job application page'
    site_number, job_id = match.groups()
    query = urllib.parse.urlencode({
        'expand': 'all',
        'onlyData': 'true',
        'finder': 'ById;Id="%s",siteNumber=%s' % (job_id, site_number),
    })
    api_url = urllib.parse.urlunparse((final.scheme, final.netloc,
        '/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails', '', query, ''))
    api_request = urllib.request.Request(api_url, headers={
        'User-Agent': UA,
        'Accept': 'application/json',
    })
    try:
        with urllib.request.urlopen(api_request, timeout=timeout) as response:
            if response.getcode() != 200:
                return False, 'Oracle requisition API HTTP %s' % response.getcode()
            payload = json.loads(response.read(2_000_000).decode('utf-8', 'replace'))
    except urllib.error.HTTPError as exc:
        return False, 'Oracle requisition API HTTP %s' % exc.code
    except Exception as exc:
        return False, 'Oracle requisition API ' + type(exc).__name__
    items = payload.get('items') if isinstance(payload, dict) else None
    if not isinstance(items, list) or len(items) != 1:
        return False, 'Oracle requisition is not present in the application API'
    item = items[0]
    if not isinstance(item, dict) or str(item.get('Id') or '') != job_id:
        return False, 'Oracle requisition ID did not match the application URL'
    title = re.sub(r'\s+', ' ', html.unescape(str(item.get('Title') or '')).casefold()).strip()
    if not title:
        return False, 'Oracle requisition has no title'
    terms = [re.sub(r'\s+', ' ', html.unescape(str(term or '')).casefold()).strip()
             for term in expected_terms]
    terms = [term for term in terms if term]
    if terms and not any(term in title or title in term for term in terms):
        return False, 'Oracle requisition title does not match the source listing'

    now = datetime.datetime.now(datetime.timezone.utc)
    for field, bound in (('ExternalPostedStartDate', 'start'), ('ExternalPostedEndDate', 'end')):
        raw = item.get(field)
        if raw in (None, ''):
            continue
        value = str(raw).strip()
        try:
            if len(value) == 10:
                day = datetime.date.fromisoformat(value)
                clock = datetime.time.max if bound == 'end' else datetime.time.min
                dt = datetime.datetime.combine(day, clock, tzinfo=datetime.timezone.utc)
            else:
                dt = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=datetime.timezone.utc)
                dt = dt.astimezone(datetime.timezone.utc)
        except (TypeError, ValueError):
            return False, 'Oracle requisition posting dates could not be parsed'
        if bound == 'start' and dt > now:
            return False, 'Oracle requisition is not posted yet'
        if bound == 'end' and dt <= now:
            return False, 'Oracle requisition posting has expired'
    return True, 'Oracle application API confirms current requisition'


def check_apply_link(url, timeout=5, expected_terms=()):
    """Verify web apply links; accept well-formed mail and phone links.

    A 200 shell alone is not enough. Require a job title or an application
    form in the response, since client-rendered job portals can show expired
    content after an otherwise successful status code.
    """
    value = str(url or '').strip()
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme in ('http', 'https'):
        host = (parsed.hostname or '').lower()
        if host.endswith('.oraclecloud.com') and re.search(r'/sites/[^/]+/job/\d+/apply(?:/|$)', parsed.path, re.I):
            return check_oracle_apply_link(value, expected_terms=expected_terms, timeout=timeout)
        return check_http_url(value, timeout=timeout, expected_terms=expected_terms,
                              preserve_apply_path=True, require_application_marker=True)
    if parsed.scheme == 'mailto':
        address = urllib.parse.unquote(parsed.path)
        if re.fullmatch(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', address, re.I):
            return True, 'valid mailto link'
        return False, 'invalid mailto link'
    if parsed.scheme == 'tel':
        number = re.sub(r'[^0-9+]', '', urllib.parse.unquote(parsed.path))
        if re.fullmatch(r'\+?[0-9]{7,15}', number):
            return True, 'valid telephone link'
        return False, 'invalid telephone link'
    return False, 'unsupported application link'


def validate_new_job_rows(rows, max_workers=12):
    """Return (valid_rows, rejected_rows) after checking each new row's listing and apply routes."""
    requests = {}
    per_row = []
    for row in rows:
        listing_url = str(row.get('source_listing_url') or row.get('source_url') or '').strip()
        apply_url = str(row.get('source_url') or '').strip()
        terms = tuple(str(term).strip() for term in (row.get('title'), row.get('title_ar')) if str(term or '').strip())
        listing_key = (listing_url, 'source', terms)
        apply_key = (apply_url, 'apply', terms)
        checks = (('source listing', listing_key), ('apply link', apply_key))
        per_row.append((row, checks))
        requests.setdefault(listing_key, (check_source_listing, (listing_url, terms)))
        requests.setdefault(apply_key, (check_apply_link, (apply_url, 5, terms)))

    outcomes = {}
    if requests:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, len(requests))) as pool:
            future_map = {pool.submit(checker, *args): key for key, (checker, args) in requests.items()}
            for future in concurrent.futures.as_completed(future_map):
                key = future_map[future]
                try:
                    outcomes[key] = future.result()
                except Exception as exc:
                    outcomes[key] = (False, type(exc).__name__)

    valid, rejected = [], []
    for row, checks in per_row:
        failures = []
        for label, key in checks:
            ok, reason = outcomes.get(key, (False, 'missing URL'))
            if not ok:
                failures.append('%s: %s' % (label, reason))
        if failures:
            rejected.append((row, failures))
        else:
            valid.append(row)
    return valid, rejected

def validate_apply_links(rows, max_workers=12):
    """Recheck apply routes for unpublished database rows before static output."""
    requests = {}
    per_row = []
    for row in rows:
        url = str(row.get('source_url') or '').strip()
        terms = tuple(str(term).strip() for term in (row.get('title'), row.get('title_ar')) if str(term or '').strip())
        key = (url, terms)
        per_row.append((row, key))
        if url:
            requests.setdefault(key, (url, terms))
    outcomes = {}
    if requests:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, len(requests))) as pool:
            future_map = {pool.submit(check_apply_link, url, 5, terms): key
                          for key, (url, terms) in requests.items()}
            for future in concurrent.futures.as_completed(future_map):
                key = future_map[future]
                try:
                    outcomes[key] = future.result()
                except Exception as exc:
                    outcomes[key] = (False, type(exc).__name__)
    valid, rejected = [], []
    for row, key in per_row:
        ok, reason = outcomes.get(key, (False, 'missing URL'))
        if ok:
            valid.append(row)
        else:
            rejected.append((row, ['apply link: ' + reason]))
    return valid, rejected


__all__ = ['check_apply_link', 'check_http_url', 'check_oracle_apply_link', 'check_source_listing', 'unavailable_reason', 'validate_apply_links', 'validate_new_job_rows']
