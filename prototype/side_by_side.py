"""Print gold vs extracted values side by side, one Markdown table per dev scenario.

Usage: .venv/bin/python prototype/side_by_side.py dev-001 dev-002 dev-003
Reads data/dev_v0.json (gold) and prototype/out/<id>.json (latest R1 run).
List items are matched by position: gold item [0] vs extracted item [0].
"""
import json, sys
MISSING = object()  # unique marker: "key not present", unlike "" or None

def get(d, key):
    if isinstance(d, dict): return d.get(key, MISSING)
    if isinstance(d, list) and isinstance(key, int) and key < len(d): return d[key]
    return MISSING

def show(v):
    if v is MISSING: return "**(not extracted)**"
    if v == "" or v == [] or v is None: return "(empty)"
    return str(v).replace("|", "\\|")

def rows(gold, ext, path, quote):
    # Generator: walks gold recursively and yields (path, gold, extracted, quote) per leaf.
    # quote = nearest extracted source_quote above this field
    q = get(ext, "source_quote")
    if q is not MISSING: quote = q
    if isinstance(gold, dict):
        for k, v in gold.items():
            if k == "source_quote": continue
            yield from rows(v, get(ext, k), f"{path}.{k}" if path else k, quote)
    elif isinstance(gold, list) and gold:
        for i, v in enumerate(gold):
            yield from rows(v, get(ext, i), f"{path}[{i}]", quote)
        # extracted items beyond the gold list length
        if isinstance(ext, list):
            for i in range(len(gold), len(ext)):
                yield f"{path}[{i}] (EXTRA, not in gold)", "-", ext[i], (get(ext[i], 'source_quote') if isinstance(ext[i], dict) else quote)
    else:
        if isinstance(gold, list) and isinstance(ext, list) and ext:
            for i, e in enumerate(ext):
                yield f"{path}[{i}] (EXTRA, gold empty)", "-", e, (get(e, 'source_quote') if isinstance(e, dict) else quote)
        else:
            yield path, gold, ext, quote


def main():
    dev = {s["id"]: s for s in json.load(open("data/dev_v0.json"))["scenarios"]}
    for sid in sys.argv[1:]:
        gold = dev[sid]["gold_diary"]
        ext = json.load(open(f"prototype/out/{sid}.json"))
        print(f"\n### {sid}\n\n| gold field | gold value | extracted value | source_quote (extracted) |\n|---|---|---|---|")
        for p, g, e, q in rows(gold, ext, "", MISSING):
            print(f"| {p} | {show(g)} | {show(e)} | {show(q) if q is not MISSING else '-'} |")
        extra_top = [k for k in ext if k not in gold]
        if extra_top: print(f"\nExtra top-level keys in extraction: {extra_top}")


if __name__ == "__main__":
    main()
