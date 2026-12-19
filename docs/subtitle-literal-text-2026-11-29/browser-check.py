"""Reproduce native WebVTT cue display on a checkout with Playwright installed."""
import json
import os
from playwright.sync_api import sync_playwright
import app

segments = [
    {"start": 0, "end": 1, "text": "Literal <b>λέξη</b> &amp;"},
    {"start": 2, "end": 3, "text": "A --> B", "speaker": "Speaker <1>"},
    {"start": 4, "end": 5, "text": "Καλημέρα", "speaker": "Α\r\n\nΒ"},
    {"start": 6, "end": 7, "text": "Next"},
]
expected = [
    [0, 1, "Literal <b>λέξη</b> &amp;"],
    [2, 3, "Speaker <1>: A --> B"],
    [4, 5, "Α   Β: Καλημέρα"],
    [6, 7, "Next"],
]
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    page = browser.new_page()
    result = page.evaluate('''async vtt => {
        const video = document.createElement('video');
        document.body.appendChild(video);
        const track = document.createElement('track');
        const url = URL.createObjectURL(new Blob([vtt], {type:'text/vtt'}));
        const ready = new Promise((resolve, reject) => {
            track.onload = resolve; track.onerror = reject;
        });
        track.kind = 'subtitles'; track.src = url; video.appendChild(track);
        track.track.mode = 'hidden';
        await ready;
        const result = Array.from(track.track.cues, c => [c.startTime, c.endTime, c.getCueAsHTML().textContent]);
        URL.revokeObjectURL(url); video.remove(); return result;
    }''', app._render_subtitles(segments, 'vtt'))
    print(json.dumps({"chromium": browser.version, "actual": result, "expected": expected}, ensure_ascii=False))
    assert result == expected
    browser.close()
