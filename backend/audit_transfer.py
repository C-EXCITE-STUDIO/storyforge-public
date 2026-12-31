"""Offline checks for a transferred story. Chapter numbers in the report start at 1."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


def audit(chapters, rules):
    names = rules.get("lanes", {})
    first = rules.get("first", {})
    if not isinstance(names, dict) or not isinstance(first, dict):
        raise ValueError("Expected lanes and first objects")
    for group in names.values():
        if not isinstance(group, list) or not group or not all(isinstance(s, str) and s.strip() for s in group):
            raise ValueError("Use a nonempty name list per lane")
    titles = defaultdict(list)
    missing = []
    found = {}
    for n, chapter in enumerate(chapters, 1):
        text = chapter["text"]
        title = re.sub(r"^\d+[\s、.]+", "", chapter["title"].strip())
        titles[title].append(n)
        lane = str(chapter.get("line", "正文"))
        if names and (lane not in names or not any(s in text for s in names[lane])):
            missing.append(n)
        for term in first:
            if term and term in text:
                found.setdefault(term, n)
    return dict(chapters=len(chapters), missing=missing,
                repeated=[seq for seq in titles.values() if len(seq) > 1],
                timing=[dict(term=t, expected=n, observed=found.get(t))
                        for t, n in first.items() if found.get(t) != n])


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("book", type=Path)
    cmd.add_argument("rules", type=Path)
    args = cmd.parse_args()
    book, rules = (json.loads(p.read_text("utf-8-sig")) for p in [args.book, args.rules])
    print(json.dumps(audit(book["chapters"], rules), ensure_ascii=False, indent=2))
