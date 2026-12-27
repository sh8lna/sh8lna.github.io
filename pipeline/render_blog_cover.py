#!/usr/bin/env python3
"""Render a Blogger cover PNG from the repository's cover.svg template.

The template stays editable as SVG. Supply two short headline lines, then upload
only the exported PNG after the article and preview have been approved.
"""
import argparse
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / 'cover.svg'
SVG_NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG_NS)


def main():
    parser = argparse.ArgumentParser(description='Export a 1200x630 Shoghlna Blogger cover PNG from cover.svg.')
    parser.add_argument('--title-line-1', help='First headline line. Defaults to the line in cover.svg.')
    parser.add_argument('--title-line-2', help='Second headline line. Defaults to the line in cover.svg.')
    parser.add_argument('--out', default=str(TEMPLATE.parent / 'assets' / 'blog-cover-sample.png'), help='PNG output path.')
    args = parser.parse_args()

    if not TEMPLATE.is_file():
        parser.error('cover.svg is missing from the project root')
    chrome = os.environ.get('CHROME_BIN') or shutil.which('google-chrome-stable') or shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        parser.error('Install Chromium or set CHROME_BIN to export the PNG')

    tree = ET.parse(TEMPLATE)
    headlines = []
    for node in tree.getroot().iter():
        if node.tag.rsplit('}', 1)[-1] != 'text' or not (node.text or '').strip():
            continue
        text = node.text.strip()
        if text not in ('شغلنا', 'sh8lna.github.io'):
            headlines.append(node)
    if len(headlines) != 2:
        parser.error('cover.svg must contain exactly two headline lines')
    if args.title_line_1 is not None:
        headlines[0].text = args.title_line_1
    if args.title_line_2 is not None:
        headlines[1].text = args.title_line_2

    output = Path(args.out).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='shoghlna-cover-') as temp_dir:
        svg_path = Path(temp_dir) / 'cover.svg'
        tree.write(svg_path, encoding='utf-8', xml_declaration=True)
        command = [
            chrome, '--headless', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
            '--force-device-scale-factor=1', '--window-size=1200,630',
            '--screenshot=' + str(output), svg_path.as_uri(),
        ]
        subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    print(output)


if __name__ == '__main__':
    main()
