# -*- coding: utf-8 -*-
"""Comment gate: comments cost tokens on every read, go stale, and give agents a place to justify a workaround.
  python -I comment_check.py              -> check every tool against comment_baseline.json; exit 1 if any file got worse
  python -I comment_check.py --update     -> accept the current state as the new baseline (after a cleanup)
Per .py / .mjs file it counts: comment lines (the module docstring is free - it is the usage contract, read by
usage.py) and excuse comments (workaround, hack, temporary, for now, quick fix, TODO, FIXME, XXX).
A file fails when either number rises above its baseline, or when a new file has any excuse comment or more than
15% comment lines. Turn a rule you would write as a comment into a gate with a clear error message instead."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, "comment_baseline.json")
NEW_FILE_MAX_SHARE = 0.15
EXCUSE = re.compile(r"(?i)\b(workaround|hack|temporar(y|ily)|for now|quick ?fix|todo|fixme|xxx)\b|זמני|עוקף|מעקף")


def comment_lines(path):
    text = open(path, encoding="utf-8", errors="ignore").read()
    lines = text.splitlines()
    marker = "#" if path.endswith(".py") else "//"
    body_start = 0
    if path.endswith(".py"):
        m = re.match(r'\s*(#[^\n]*\n)*\s*("""|\'\'\')', text)
        if m:
            q = m.group(2)
            end = text.find(q, m.end())
            if end != -1:
                body_start = text[:end + 3].count("\n") + 1
    comments = []
    code = 0
    for i, line in enumerate(lines):
        s = line.strip()
        if i < body_start or not s or s.startswith("# -*-") or s.startswith("#!"):
            continue
        if s.startswith(marker) or (marker == "//" and s.startswith(("/*", "*"))):
            comments.append(s)
        else:
            code += 1
            pos = line.find(" " + marker + " ")
            if pos != -1 and line.count('"', 0, pos) % 2 == 0 and line.count("'", 0, pos) % 2 == 0:
                comments.append(line[pos:].strip())
    excuses = sum(1 for c in comments if EXCUSE.search(c))
    return len(comments), excuses, code


def scan():
    out = {}
    for name in sorted(os.listdir(HERE)):
        if name.endswith((".py", ".mjs")) and name != os.path.basename(__file__):
            n, e, code = comment_lines(os.path.join(HERE, name))
            out[name] = {"comments": n, "excuses": e, "code": code}
    return out


def main():
    current = scan()
    if "--update" in sys.argv:
        json.dump({k: {"comments": v["comments"], "excuses": v["excuses"]} for k, v in current.items()},
                  open(BASELINE, "w", encoding="utf-8"), indent=1, sort_keys=True)
        print(f"baseline written for {len(current)} files")
        return 0
    base = json.load(open(BASELINE, encoding="utf-8")) if os.path.exists(BASELINE) else {}
    problems = []
    for name, v in current.items():
        b = base.get(name)
        if b is None:
            share = v["comments"] / max(1, v["comments"] + v["code"])
            if v["excuses"]:
                problems.append(f"{name}: new file has {v['excuses']} excuse comment(s) - fix the cause or add a gate")
            if share > NEW_FILE_MAX_SHARE:
                problems.append(f"{name}: new file is {share:.0%} comments (max {NEW_FILE_MAX_SHARE:.0%}) - "
                                "keep usage in the module docstring, move rules into gates")
            continue
        if v["excuses"] > b["excuses"]:
            problems.append(f"{name}: excuse comments {b['excuses']} -> {v['excuses']} - fix the cause or add a gate")
        if v["comments"] > b["comments"]:
            problems.append(f"{name}: comment lines {b['comments']} -> {v['comments']} - say it in the docstring "
                            "usage, a clear error message or a gate, not a comment")
    if problems:
        print("COMMENTS FAIL")
        print("\n".join("  " + p for p in problems))
        return 1
    total = sum(v["comments"] for v in current.values())
    print(f"COMMENTS OK ({len(current)} files, {total} comment lines, none added)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
