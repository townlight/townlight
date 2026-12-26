# SPDX-License-Identifier: Apache-2.0
"""Check a WebVTT captions file and read its words.

The website and the city host run apart, so each has its own copy of this
file: ``portal/website/webvtt.py`` and
``desktop/runtime/python-services/townlight_runtime/webvtt.py``.  Keep them the
same; a test compares them.

The file is hostile until it passes.  The check refuses and never repairs: the
bytes that a person approved are the bytes that a resident gets.  It allows only
what a browser reads the same way, so the transcript and the captions agree.
"""
import html
import re
from dataclasses import dataclass, field

MAX_BYTES = 2 * 1024**2
MAX_CUES = 20000
MAX_LINE = 1000
MAX_CUE_TEXT = 4000
PARAGRAPH_MS = 60_000

TIME = r"(?:([0-9]{2,3}):)?([0-5][0-9]):([0-5][0-9])\.([0-9]{3})"
TIMING = re.compile(rf"{TIME}[ \t]+-->[ \t]+{TIME}((?:[ \t]+[^ \t]+)*)[ \t]*")
SETTING = re.compile(r"(?:vertical|line|position|size|align):[A-Za-z0-9.,%-]{1,40}")
SRT_TIMING = re.compile(r"[0-9]{1,3}:[0-9]{2}:[0-9]{2},[0-9]{3}[ \t]*-->")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
TAG = re.compile(
    r"<(?:(?P<end>/(?:c|i|b|u|ruby|rt|v|lang))"
    r"|(?P<start>c|i|b|u|ruby|rt|v|lang)(?:\.[A-Za-z0-9_-]{1,60})*(?:[ \t\n](?P<note>[^<>]{0,200}))?"
    rf"|{TIME})>"
)


# Every message that this check can give.  They repeat nothing from the file.
FILE_PROBLEMS = {
    "empty": "The captions file is empty.",
    "large": "The captions file is larger than 2 MB.",
    "encoding": "The captions file is not UTF-8 text. Save it again as UTF-8.",
    "control": "The captions file has hidden control characters, so it is not a plain text file.",
    "srt": "This is an SRT file. Save the captions as WebVTT, a file that ends in .vtt.",
    "other": "This is not a WebVTT file. The first line must be WEBVTT.",
    "many": f"The file has more than {MAX_CUES} captions.",
    "wordless": "The file has no captions with words in them.",
}
LINE_PROBLEMS = {
    "tag": "these captions have a tag that captions cannot use. Remove it and save the file again.",
    "long": f"this line is longer than {MAX_LINE} characters.",
    "header": "put an empty line between the WEBVTT part and the first caption.",
    "note": "a note runs into a caption. Put an empty line between them.",
    "style": "this file has style or region settings. Save the captions again without them.",
    "untimed": "this text has no start and end time.",
    "timing": "the start and end time are not written the WebVTT way.",
    "backwards": "the caption ends before it starts.",
    "order": "the caption starts before the one above it.",
    "together": "two captions run together. Put an empty line between them.",
    "words": f"one caption has more than {MAX_CUE_TEXT} characters.",
}


class CaptionsError(ValueError):
    """The file is refused.  The message is one of the lists above, so it is safe to show."""

    def __init__(self, problem, line=None):
        super().__init__(FILE_PROBLEMS[problem] if line is None else f"Line {line}: {LINE_PROBLEMS[problem]}")


def is_captions_message(text):
    """Say if ``text`` is exactly one message of this check."""
    if not isinstance(text, str):
        return False
    line = re.fullmatch(r"Line [1-9][0-9]{0,6}: (.+)", text)
    return line[1] in LINE_PROBLEMS.values() if line else text in FILE_PROBLEMS.values()


@dataclass
class Cue:
    start_ms: int
    end_ms: int
    # (speaker, words) in reading order; the speaker is "" when the file names none.
    parts: list = field(default_factory=list)


def _milliseconds(hours, minutes, seconds, thousandths):
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(thousandths)


def _words(text):
    # A coded control character must not come back after the check for raw ones.
    return " ".join(CONTROL.sub(" ", html.unescape(text)).split())


def _parts(text, number):
    parts, speaker, words, place = [], "", [], 0

    def finish():
        found = _words("".join(words))
        if found:
            parts.append((speaker, found))
        words.clear()

    for tag in TAG.finditer(text):
        words.append(text[place:tag.start()])
        place = tag.end()
        if tag["start"] == "v" or tag["end"] == "/v":
            finish()
            speaker = _words(tag["note"] or "") if tag["start"] else ""
    words.append(text[place:])
    if "<" in TAG.sub("", text):
        raise CaptionsError("tag", number)
    finish()
    return parts


def read_captions(contents):
    """Return the cues of a WebVTT file, or raise CaptionsError."""
    if not contents:
        raise CaptionsError("empty")
    if len(contents) > MAX_BYTES:
        raise CaptionsError("large")
    try:
        text = contents.decode("utf-8")
    except UnicodeDecodeError:
        raise CaptionsError("encoding") from None
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if CONTROL.search(text):
        raise CaptionsError("control")
    lines = text.split("\n")
    if re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) is None:
        if SRT_TIMING.search(text[:4000]):
            raise CaptionsError("srt")
        raise CaptionsError("other")
    for number, line in enumerate(lines, 1):
        if len(line) > MAX_LINE:
            raise CaptionsError("long", number)

    place = 0
    while place < len(lines) and lines[place]:
        if "-->" in lines[place]:
            raise CaptionsError("header", place + 1)
        place += 1
    cues = []
    while place < len(lines):
        if not lines[place]:
            place += 1
            continue
        first = place
        while place < len(lines) and lines[place]:
            place += 1
        block = lines[first:place]
        if not any("-->" in line for line in block[:2]):
            if re.fullmatch(r"NOTE(?:[ \t].*)?", block[0]):
                if any("-->" in line for line in block):
                    raise CaptionsError("note", first + 1)
                continue
            if re.fullmatch(r"(?:STYLE|REGION)[ \t]*", block[0]):
                raise CaptionsError("style", first + 1)
            raise CaptionsError("untimed", first + 1)
        at = 0 if "-->" in block[0] else 1
        number = first + at + 1
        timing = TIMING.fullmatch(block[at])
        if timing is None or not all(SETTING.fullmatch(item) for item in timing[9].split()):
            raise CaptionsError("timing", number)
        start, end = _milliseconds(*timing.group(1, 2, 3, 4)), _milliseconds(*timing.group(5, 6, 7, 8))
        if end <= start:
            raise CaptionsError("backwards", number)
        if cues and start < cues[-1].start_ms:
            raise CaptionsError("order", number)
        payload = block[at + 1:]
        if any("-->" in line for line in payload):
            raise CaptionsError("together", number)
        payload = "\n".join(payload)
        if len(payload) > MAX_CUE_TEXT:
            raise CaptionsError("words", number)
        if len(cues) == MAX_CUES:
            raise CaptionsError("many")
        cues.append(Cue(start, end, _parts(payload, number)))
    if not any(cue.parts for cue in cues):
        raise CaptionsError("wordless")
    return cues


def transcript(cues):
    """Join captions into paragraphs: a new one for each speaker, and about each minute."""
    paragraphs = []
    for cue in cues:
        for speaker, words in cue.parts:
            last = paragraphs[-1] if paragraphs else None
            if last and last["speaker"] == speaker and cue.start_ms - last["start_ms"] < PARAGRAPH_MS:
                last["words"].append(words)
            else:
                paragraphs.append({"start_ms": cue.start_ms, "speaker": speaker, "words": [words]})
    return [{
        "time": f"{p['start_ms'] // 3600000}:{p['start_ms'] // 60000 % 60:02}:{p['start_ms'] // 1000 % 60:02}",
        "speaker": p["speaker"], "text": " ".join(p["words"]),
    } for p in paragraphs]
