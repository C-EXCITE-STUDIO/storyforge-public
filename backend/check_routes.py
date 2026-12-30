"""Compare literal API calls in Vue/JS with the runtime Flask method and path pairs."""

import csv
import os
import re
import sys
import tempfile
from pathlib import Path


def norm(s):
    return re.sub(r"<[^>]+>|\$\{[^}]+\}", ":id", s.split("?")[0])


def find(folder):
    out = {}
    for f in sorted(Path(folder + "/storyforge-app/src").rglob("*")):
        if f.suffix not in (".js", ".vue"):
            continue
        s = f.read_text("utf8")
        s = re.sub(r"\$\{[^}\n]+\}", ":id", s)
        for m in re.finditer(
            r"""(?:(?:service|axios)\.(?:get|post|put|delete)\(|url\s*:\s*|fetch\(\s*)['"`][^'"`\n]*?(/api/[^'"`\n]*)['"`]""",
            s,
        ):
            suffix = s[m.end() : m.end() + 120]
            method = re.match(r"""\s*,\s*\{?\s*method:\s*['"](\w+)""", suffix)
            key = (norm(m[1]), method[1].upper() if method else "GET")
            if m[0].startswith(("service.", "axios.")):
                key = (key[0], m[0].split("(")[0].split(".")[1].upper())
            out.setdefault(key, []).append(f.name + "#" + str(s[: m.start()].count("\n") + 1))
    return out


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(STORYFORGE_HOME=tmp, DB_PATH=str(Path(tmp) / "routes.db"))
        from app import create_app
        from app.models.database import engine

        routes = {
            (norm(rule.rule), method)
            for rule in create_app().url_map.iter_rules()
            for method in rule.methods - {"HEAD", "OPTIONS"}
        }
        engine.dispose()
    calls = find(str(root))
    missing = calls.keys() - routes
    print(f"{len(calls) - len(missing)}/{len(calls)} method/path pairs matched")
    if "--write" in sys.argv:
        with (root / "docs/routes.csv").open("w", newline="", encoding="utf-8-sig") as fp:
            writer = csv.writer(fp, lineterminator="\n")
            writer.writerow(["方法", "前端路徑樣板", "靜態路由匹配", "來源檔案及行號"])
            for key in sorted(calls):
                writer.writerow(
                    [
                        key[1],
                        key[0],
                        "缺少對應" if key in missing else "匹配",
                        ", ".join(calls[key]),
                    ]
                )
    for key in sorted(missing):
        print(*key)
    sys.exit(bool(missing))
