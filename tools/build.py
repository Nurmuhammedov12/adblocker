#!/usr/bin/env python3
"""Übersetzt Filterlisten (eigene Liste, hosts- oder EasyList-Format) in
declarativeNetRequest-Regeln für die Extension.

    python3 tools/build.py                          # nur blocklist.txt
    python3 tools/build.py blocklist.txt easylist.txt
"""
from __future__ import annotations

import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_FILE = ROOT / "extension" / "rules" / "rules.json"
ICON_DIR = ROOT / "extension" / "icons"
YOUTUBE_LIST = ROOT / "youtube.txt"
YOUTUBE_CSS = ROOT / "extension" / "youtube" / "hide.css"

MAX_RULES = 30_000

RESOURCE_TYPES = {
    "script": "script",
    "image": "image",
    "stylesheet": "stylesheet",
    "object": "object",
    "xmlhttprequest": "xmlhttprequest",
    "subdocument": "sub_frame",
    "ping": "ping",
    "media": "media",
    "font": "font",
    "websocket": "websocket",
    "other": "other",
}

DOMAIN = r"(?:[a-z0-9_-]+\.)+[a-z0-9-]{2,}"
PLAIN_DOMAIN = re.compile(rf"^{DOMAIN}$", re.I)
ANCHORED_DOMAIN = re.compile(rf"^\|\|({DOMAIN})\^$", re.I)
HOSTS_LINE = re.compile(r"^(?:0\.0\.0\.0|127\.0\.0\.1|::1?)\s+(\S+)")
COSMETIC = re.compile(r"#[@?$]?#")


class Skip(Exception):
    """Zeile wird bewusst nicht übernommen; die Meldung nennt den Grund."""


def parse_options(text: str, is_exception: bool) -> tuple[dict, bool]:

    condition: dict = {}
    types, excluded_types = [], []
    document = False

    for option in text.split(","):
        negated = option.startswith("~")
        name, _, value = option.lstrip("~").partition("=")
        name = name.lower()

        if name in RESOURCE_TYPES:
            (excluded_types if negated else types).append(RESOURCE_TYPES[name])
        elif name in ("third-party", "3p"):
            condition["domainType"] = "firstParty" if negated else "thirdParty"
        elif name == "match-case":
            condition["isUrlFilterCaseSensitive"] = True
        elif name in ("domain", "from") and value:
            included, excluded = [], []
            for domain in value.lower().split("|"):
                target = excluded if domain.startswith("~") else included
                domain = domain.lstrip("~")
                if not PLAIN_DOMAIN.match(domain):
                    raise Skip("nicht unterstützte Domain-Angabe")
                target.append(domain)
            if included:
                condition["initiatorDomains"] = sorted(included)
            if excluded:
                condition["excludedInitiatorDomains"] = sorted(excluded)
        elif name == "document" and not negated:
            if is_exception:
                document = True
            else:
                types.append("main_frame")
        else:

            raise Skip(f"Option ${name} nicht unterstützt")

    if types:
        condition["resourceTypes"] = sorted(set(types))
    elif excluded_types:
        condition["excludedResourceTypes"] = sorted(set(excluded_types))
    return condition, document


def parse_line(line: str) -> tuple[str, dict, str | None] | None:

    line = line.strip()
    if not line or line.startswith(("!", "[")) or re.match(r"#+(\s|$)", line):
        return None
    if COSMETIC.search(line):
        raise Skip("kosmetischer Filter (Elemente ausblenden)")

    hosts = HOSTS_LINE.match(line)
    if hosts:
        host = hosts.group(1).lower()
        if not PLAIN_DOMAIN.match(host):
            return None
        line = f"||{host}^"
    elif line.startswith("#"):
        return None

    action = "block"
    if line.startswith("@@"):
        action, line = "allow", line[2:]

    if line.startswith("/") and re.search(r"/(\$[a-z0-9~,=|._-]+)?$", line) and re.search(r"[\\()\[\]{}+]", line):
        raise Skip("regulärer Ausdruck")

    pattern, _, options = line.partition("$")
    condition, document = parse_options(options, action == "allow") if options else ({}, False)

    if PLAIN_DOMAIN.match(pattern) and not pattern.lower().endswith((".js", ".gif", ".png", ".jpg", ".php", ".html")):
        pattern = f"||{pattern}^"

    if not pattern.isascii():
        raise Skip("Nicht-ASCII-Zeichen (Domain bitte als Punycode angeben)")
    if pattern.strip("*|^") == "" or pattern.startswith("||*"):
        raise Skip("Muster zu allgemein oder ungültig")

    anchored = ANCHORED_DOMAIN.match(pattern)

    if document:
        if not anchored:
            raise Skip("$document nur für ganze Domains unterstützt")
        condition["resourceTypes"] = ["main_frame", "sub_frame"]
        condition["urlFilter"] = pattern.lower()
        return "allowAllRequests", condition, None

    if anchored:
        return action, condition, anchored.group(1).lower()

    condition["urlFilter"] = pattern
    return action, condition, None


def convert(lines) -> tuple[list[dict], Counter]:

    skipped: Counter = Counter()
    domain_groups: dict[tuple[str, str], set[str]] = {}
    singles: dict[tuple[str, str], None] = {}

    for line in lines:
        try:
            parsed = parse_line(line)
        except Skip as reason:
            skipped[str(reason)] += 1
            continue
        if parsed is None:
            continue
        action, condition, domain = parsed
        key = (action, json.dumps(condition, sort_keys=True))
        if domain:
            domain_groups.setdefault(key, set()).add(domain)
        else:
            singles[key] = None


    entries = [
        (action, {**json.loads(options), "requestDomains": sorted(domains)})
        for (action, options), domains in domain_groups.items()
    ]
    entries += [(action, json.loads(condition)) for action, condition in singles]

    rules = [
        {
            "id": rule_id,
            "priority": 1 if action == "block" else 2,
            "action": {"type": action},
            "condition": condition,
        }
        for rule_id, (action, condition) in enumerate(entries, start=1)
    ]
    return rules, skipped


def build_css(lines) -> str:
    selectors = dict.fromkeys(line.strip() for line in lines)
    return "".join(
        f"{selector} {{ display: none !important; }}\n"
        for selector in selectors
        if selector and not selector.startswith("!") and not set("{}") & set(selector)
    )


def write_icon(path: Path, size: int) -> None:

    center = (size - 1) / 2
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            dx, dy = abs(x - center), abs(y - center)
            inside = max(dx, dy) <= size * 0.47 and dx + dy <= size * 0.66
            bar = dx <= size * 0.27 and dy <= size * 0.08
            if not inside:
                rows += bytes((0, 0, 0, 0))
            elif bar:
                rows += bytes((255, 255, 255, 255))
            else:
                rows += bytes((204, 41, 54, 255))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b"")
    )


def main(argv: list[str]) -> int:
    sources = [Path(a) for a in argv] or [ROOT / "blocklist.txt"]
    lines: list[str] = []
    for source in sources:
        if not source.is_file():
            print(f"Fehler: Datei nicht gefunden: {source}", file=sys.stderr)
            return 1
        lines += source.read_text(encoding="utf-8-sig").splitlines()

    rules, skipped = convert(lines)
    if len(rules) > MAX_RULES:
        print(f"Warnung: {len(rules)} Regeln, auf {MAX_RULES} gekürzt.", file=sys.stderr)

        rules = sorted(rules, key=lambda r: -r["priority"])[:MAX_RULES]

    RULES_FILE.parent.mkdir(parents=True, exist_ok=True)
    RULES_FILE.write_text(json.dumps(rules, indent=1) + "\n", encoding="utf-8")
    YOUTUBE_CSS.parent.mkdir(parents=True, exist_ok=True)
    css = build_css(YOUTUBE_LIST.read_text(encoding="utf-8-sig").splitlines())
    YOUTUBE_CSS.write_text(css, encoding="utf-8")
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 48, 128):
        write_icon(ICON_DIR / f"icon{size}.png", size)

    domains = sum(len(r["condition"].get("requestDomains", [])) for r in rules)
    print(f"{len(rules)} Regeln geschrieben ({domains} Domains zusammengefasst) -> {RULES_FILE}")
    print(f"{css.count(chr(10))} YouTube-Selektoren -> {YOUTUBE_CSS}")
    for reason, count in skipped.most_common():
        print(f"  übersprungen: {count:>5} × {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
