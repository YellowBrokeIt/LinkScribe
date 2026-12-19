#!/usr/bin/env python3
"""Network-free real Chromium test of the exact production highlight renderer.

This is a DOM/CSS check, not the HTTP/browser workflow or acoustic inference.
The full browser QA also exercises the production API and saved edit paths.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_highlights import select_highlights
from smoke_browser import HIGHLIGHT_SPEAKERS


def run(html_path, executable, output):
    from playwright.sync_api import sync_playwright
    raw = html_path.read_bytes()
    html = raw.decode("utf-8")
    style = html[html.index("<style>"):html.index("</style>") + len("</style>")]
    # Pull the exact helper and renderer from the production HTML. No alternate
    # rendering implementation and no network request to a blocked local URL.
    helper = html[html.index(" function addButton("):html.index(" function renderWarnings(")]
    renderer = html[html.index(" function sourceTime("):html.index(" function rememberEditorSource(")]
    segments = deepcopy(HIGHLIGHT_SPEAKERS)
    highlights = select_highlights(segments, "en")
    report = {"html_sha256": hashlib.sha256(raw).hexdigest(), "checks": [], "scope": "real Chromium DOM only"}
    errors = []
    try:
        with sync_playwright() as p:
            args = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if executable:
                args["executable_path"] = executable
            browser = p.chromium.launch(**args)
            report["browser"] = browser.version
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_content('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">' + style +
                             '<main><section id="highlights-result" class="highlights-result"></section></main>')
            page.add_script_tag(content=helper + renderer + "\nwindow.selected = null;")
            def draw(source):
                page.evaluate("""([h,s]) => {
                    const target=document.querySelector('#highlights-result'), jump=i=>window.selected=i;
                    if(renderHighlights.length===3)renderHighlights(target,h,jump); // exact parent signature
                    else renderHighlights(target,h,s,jump);
                }""", [highlights, source])
            def check(name, callback):
                try:
                    callback()
                    report["checks"].append({"name": name, "pass": True})
                except Exception as exc:
                    report["checks"].append({"name": name, "pass": False, "error": str(exc)})
            draw(segments)
            section = page.locator("#highlights-result")
            def exact_turns():
                turns = section.locator(".highlight-turn")
                assert turns.count() == len(segments), f"Expected {len(segments)} source-bound turns, got {turns.count()}"
                for i, segment in enumerate(segments):
                    label = f"Source segment {i+1} · " + ("Speaker label: " + segment["speaker"] if segment.get("speaker") else "No speaker label")
                    assert turns.nth(i).locator(".highlight-speaker").text_content() == label
                    assert turns.nth(i).locator("pre").text_content() == segment["text"]
            check("exact_source_turns_and_unknown_label", exact_turns)
            def inert_markup():
                assert not section.locator("img,script").count()
                assert not page.evaluate("Boolean(window.highlightLabelExecuted)")
            check("literal_labels_and_speech", inert_markup)
            def mobile():
                size = page.evaluate("[document.documentElement.clientWidth, document.documentElement.scrollWidth]")
                assert size[1] <= size[0] + 1, size
            check("mobile_no_horizontal_overflow", mobile)
            def jump():
                section.locator("button").first.click()
                assert page.evaluate("window.selected") == 0
            check("source_jump", jump)
            def raw_fallback():
                for bad in (None, [{**s, "text": "changed"} for s in segments], segments[:1],
                            [{k:v for k,v in s.items() if k != "speaker"} for s in segments]):
                    draw(bad)
                    assert not section.locator(".highlight-turn").count()
                    assert section.locator("pre").text_content() == highlights["excerpts"][0]["text"]
            check("unbound_or_unlabelled_raw_fallback", raw_fallback)
            browser.close()
    finally:
        report["page_errors"] = errors
        report["pass"] = all(c["pass"] for c in report["checks"]) and not errors and len(report["checks"]) == 5
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return int(not report["pass"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=ROOT / "static/index.html")
    parser.add_argument("--browser-executable")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.html, args.browser_executable, args.output))
