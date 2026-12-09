# -*- coding: utf-8 -*-
"""Print how to run a pipeline tool without reading its source - its module docstring only.
  python -I usage.py             -> every tool with the first line of its usage
  python -I usage.py page_check  -> the full usage of one tool
Read this instead of opening a tool file: the docstring is the contract, the code is not needed to run it."""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def doc(path):
    text = open(path, encoding="utf-8", errors="ignore").read()
    if path.endswith(".py"):
        try:
            return ast.get_docstring(ast.parse(text)) or ""
        except SyntaxError:
            return ""
    m = re.match(r"\s*(?:#![^\n]*\n)?\s*/\*\*?(.*?)\*/", text, re.S)
    if m:
        return "\n".join(l.strip().lstrip("* ").rstrip() for l in m.group(1).splitlines()).strip()
    lines = [l[2:].strip() for l in text.splitlines()[:30] if l.startswith("//")]
    return "\n".join(lines)


def tools():
    return sorted(n for n in os.listdir(HERE) if n.endswith((".py", ".mjs", ".ps1")) and not n.startswith("_"))


def main():
    if len(sys.argv) > 1:
        want = sys.argv[1]
        match = [n for n in tools() if os.path.splitext(n)[0] == want or n == want]
        if not match:
            print(f"no tool named {want}. Run usage.py with no argument for the list.")
            return 1
        print(doc(os.path.join(HERE, match[0])) or f"{match[0]} has no usage docstring.")
        return 0
    for n in tools():
        first = (doc(os.path.join(HERE, n)).splitlines() or ["(no usage docstring)"])[0]
        print(f"{n:28} {first[:110]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
