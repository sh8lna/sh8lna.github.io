#!/usr/bin/env python3
"""Collect up to ten Egypt-verified Marriott careers postings per pass.

The location and Apply link are taken from each public job detail page. Salary
and contact fields may be extracted transiently from JobPosting metadata; the
description itself is never saved.
"""
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

DATA = os.environ.get('SH8LNA_DATA', '/tmp')
OUT = os.path.join(DATA, 'marriott_jobs.json')
LIST_URL = (
    'https://careers.marriott.com/jobs?radius=15&location_type=5'
    '&location_name=1113%20Corniche%20El%20Nil%2C%20Cairo&enable_kilometers=false'
)
LIMIT = max(1, min(20, int(os.environ.get('MARRIOTT_MAX_JOBS', '10'))))
UA = 'Mozilla/5.0 (compatible; ShoghlnaJobCollector/1.0)'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from job_metadata import extract_job_metadata
from mustakbil import decode_objects
from source_validation import unavailable_reason
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.content = []

    def text(self):
        return ''.join(x if isinstance(x, str) else x.text() for x in self.content)


class TreeParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('document')
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag.lower(), attrs)
        self.stack[-1].content.append(node)
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].content.append(Node(tag.lower(), attrs))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].content.append(data)


def walk(node):
    for item in node.content:
        if isinstance(item, Node):
            yield item
            yield from walk(item)


def has_class(node, name):
    return name in str(node.attrs.get('class', '')).split()


def get_html(url):
    req = Request(url, headers={'User-Agent': UA, 'Accept': 'text/html,application/xhtml+xml'})
    with urlopen(req, timeout=30) as response:
        return response.geturl(), response.read().decode('utf-8', 'replace')


def write_rows(rows):
    os.makedirs(DATA, exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False)


def job_city(map_url):
    query = parse_qs(urlparse(map_url).query).get('q', [''])[0]
    place = unquote(query).lower()
    if 'egypt' not in place:
        return None
    if re.search(r'\bgiza\b', place):
        return 'Giza'
    if re.search(r'\bcairo\b', place):
        return 'Cairo'
    return None


def main():
    rows = []
    try:
        _, list_html = get_html(LIST_URL)
    except Exception as exc:
        write_rows(rows)
        print('Marriott list fetch failed:', type(exc).__name__)
        return

    parser = TreeParser()
    parser.feed(list_html)
    cards = [n for n in walk(parser.root) if has_class(n, 'results-list__item')]
    seen = set()
    for index, card in enumerate(cards[:LIMIT]):
        anchors = [n for n in walk(card) if n.tag == 'a' and n.attrs.get('href')]
        title_link = next((a for a in anchors if has_class(a, 'results-list__item-title--link')), None)
        if not title_link:
            continue
        title = re.sub(r'\s+', ' ', title_link.text()).strip()
        detail_url = urljoin(LIST_URL, title_link.attrs['href'])
        if not title or detail_url in seen:
            continue
        seen.add(detail_url)

        try:
            _, detail_html = get_html(detail_url)
        except Exception as exc:
            print('Marriott detail skipped:', type(exc).__name__)
            continue
        detail_parser = TreeParser()
        detail_parser.feed(detail_html)
        if unavailable_reason(detail_html):
            print('Marriott detail skipped: source reports job unavailable')
            continue
        detail_nodes = list(walk(detail_parser.root))
        detail_anchors = [n for n in detail_nodes if n.tag == 'a' and n.attrs.get('href')]
        map_link = next((a.attrs['href'] for a in detail_anchors if 'maps.google.' in a.attrs['href'] and 'maps' in a.attrs['href']), None)
        city = job_city(map_link or '')
        if not city:
            continue

        apply_link = None
        for anchor in detail_anchors:
            href = urljoin(detail_url, anchor.attrs['href'])
            text = re.sub(r'\s+', ' ', anchor.text()).strip().lower()
            host = (urlparse(href).hostname or '').lower()
            if ('apply' in text or '/apply/' in urlparse(href).path.lower()) and host.endswith('oraclecloud.com'):
                apply_link = href
                break
        if not apply_link:
            continue

        path = urlparse(detail_url).path
        match = re.search(r'/job/([^/]+)$', path)
        if not match:
            continue
        external_id = 'marriott-' + match.group(1)
        metadata = extract_job_metadata('')
        try:
            structured = next((obj for obj in decode_objects(detail_html) if 'JobPosting' in ({obj.get('@type')} if isinstance(obj.get('@type'), str) else set(obj.get('@type') or []))), None)
            if structured:
                metadata = extract_job_metadata(structured.get('description'))
        except Exception:
            pass
        rows.append({
            'external_id': external_id,
            'title': title,
            'company': 'Marriott International',
            'city': city,
            'country': 'Egypt',
            'source': 'marriott.com',
            # Preserve Marriott's original Apply button destination.
            'url': apply_link,
            'listing_url': detail_url,
            'posted': None,
            'metadata': metadata,
        })
        if index + 1 < min(LIMIT, len(cards)):
            time.sleep(0.25)

    write_rows(rows)
    print('Marriott Egypt postings with original Apply links:', len(rows), '(limit', LIMIT, ')')


if __name__ == '__main__':
    main()
