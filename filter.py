import base64
import json
import os
import re
import urllib.request
from collections import Counter
from urllib.parse import parse_qs, quote, unquote, urlparse

SOURCE_URL = "https://raw.githubusercontent.com/Barabama/FreeNodes/refs/heads/main/nodes/merged.txt"
OUTPUT_PATH = "output/filtered.txt"
KEEP_SCHEMES = {"vless", "vmess", "trojan", "ss", "anytls"}
CAPS = {"TW": 999, "HK": 999, "US": 40}
REGION_ORDER = {"TW": 0, "US": 1, "HK": 2}


def fetch_lines(url):
    raw = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "ignore").strip()
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if len(lines) == 1 and "://" not in lines[0]:
        decoded = base64.b64decode(lines[0] + "=" * (-len(lines[0]) % 4)).decode("utf-8", "ignore")
        lines = [line.strip() for line in decoded.splitlines() if line.strip()]
    return lines


def node_name(line):
    scheme = line.split("://", 1)[0].lower()
    if scheme == "vmess":
        try:
            body = line.split("://", 1)[1]
            data = json.loads(base64.b64decode(body + "=" * (-len(body) % 4)).decode("utf-8", "ignore"))
            return str(data.get("ps", ""))
        except Exception:
            return ""
    return unquote(line.split("#", 1)[1]) if "#" in line else ""


def region_of(name):
    if "🇹🇼" in name or "台湾" in name or re.search(r"\bTW\b|Taiwan", name, re.I):
        return "TW"
    if "🇭🇰" in name or "香港" in name or re.search(r"\bHK\b|Hong Kong", name, re.I):
        return "HK"
    if "🇺🇸" in name or "美国" in name or re.search(r"\bUS\b|USA|United States", name, re.I):
        return "US"
    return None


def host_port(line):
    try:
        parsed = urlparse(line)
        return parsed.hostname or "", parsed.port
    except Exception:
        return "", None


def main():
    lines = fetch_lines(SOURCE_URL)
    kept = []
    seen = set()
    for line in lines:
        if "://" not in line:
            continue
        scheme = line.split("://", 1)[0].lower()
        if scheme not in KEEP_SCHEMES:
            continue
        name = node_name(line)
        region = region_of(name)
        if region not in CAPS:
            continue
        host, port = host_port(line)
        if host.startswith("192.0.2.") or port == 1:
            continue
        if scheme == "vless":
            query = parse_qs(urlparse(line).query)
            if query.get("security", [""])[0] == "reality" and query.get("type", [""])[0] == "ws":
                continue
        output = line
        if scheme != "vmess" and "#" in line:
            base, fragment = line.split("#", 1)
            output = base + "#" + quote(unquote(fragment), safe="")
        if output in seen:
            continue
        seen.add(output)
        kept.append((region, scheme, name, output))

    kept.sort(key=lambda item: (0 if "TW_39" in item[2] else 1, REGION_ORDER[item[0]]))
    counts = Counter()
    final_lines = []
    for region, scheme, name, output in kept:
        if counts[region] >= CAPS[region]:
            continue
        counts[region] += 1
        final_lines.append(output)

    if not any("TW_39" in node_name(line) for line in final_lines):
        carried = None
        if os.path.exists(OUTPUT_PATH):
            with open(OUTPUT_PATH, encoding="utf-8") as handle:
                old_raw = handle.read().strip()
            old_lines = [line.strip() for line in old_raw.splitlines() if line.strip()]
            if len(old_lines) == 1 and "://" not in old_lines[0]:
                decoded = base64.b64decode(old_lines[0] + "=" * (-len(old_lines[0]) % 4)).decode("utf-8", "ignore")
                old_lines = [line.strip() for line in decoded.splitlines() if line.strip()]
            for old_line in old_lines:
                if "TW_39" in node_name(old_line):
                    carried = old_line
                    break
        if carried is None:
            raise SystemExit("TW_39 missing after filtering; refusing to write output")
        final_lines.insert(0, carried)
        counts["TW"] += 1
        print("TW_39 carried over from previous output")

    encoded = base64.b64encode("\n".join(final_lines).encode()).decode()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        handle.write(encoded + "\n")
    print(f"kept={len(final_lines)} regions={dict(counts)}")


if __name__ == "__main__":
    main()
