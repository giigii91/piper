"""Command-line mappings that survive every shell.

Windows PowerShell 5.1 (and PowerShell 7 before 7.3) drops the double quotes
inside an argument passed to a native program, so ``--joint '{"steps":80}'``
reaches Python as ``{steps:80}``. ``parse_mapping`` accepts:

* strict JSON: ``{"steps": 80, "objective": {"worst_pair": 0.3}}``;
* the same text with the quotes removed by the shell: ``{steps:80,objective:{worst_pair:0.3}}``
  (bare words become strings; ``true``, ``false``, ``null`` and numbers keep their type);
* ``@path`` to a JSON file (needed for string values containing ``:`` ``,`` ``{`` or ``}``,
  such as Windows paths with a drive letter).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_TOKEN = re.compile(r'\s*("(?:[^"\\]|\\.)*"|[{}\[\],:]|[^{}\[\],:]+)')


def _relaxed(text):
    pieces = []
    for match in _TOKEN.finditer(text):
        token = match.group(1)
        if token in "{}[],:" or token.startswith('"'):
            pieces.append(token)
            continue
        word = token.strip()
        if word in {"true", "false", "null"}:
            pieces.append(word)
            continue
        try:
            float(word)
            pieces.append(word)
        except ValueError:
            pieces.append(json.dumps(word))
    return json.loads("".join(pieces))


def parse_mapping(text):
    text = text.strip()
    if text.startswith("@"):
        text = Path(text[1:]).read_text(encoding="utf-8-sig")  # PowerShell 5.1 Set-Content -Encoding utf8 writes a BOM
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        result = _relaxed(text)
    if not isinstance(result, dict):
        raise ValueError("expected a JSON object")
    return result
