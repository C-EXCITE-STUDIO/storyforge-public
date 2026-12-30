"""Non-destructive Markdown exchange. Only manage files we created."""

import hashlib
import re
from pathlib import Path

from ..models.database import GraphNodeDB
from .novel_graph import NovelGraph


def root_for(project):
    if not project.vault_path:
        raise ValueError("請先連接 Vault")
    root = Path(project.vault_path).resolve(strict=True)
    if not root.is_dir() or root == Path(root.anchor):
        raise ValueError("無效 Vault")
    return root


def stamp(text):
    return hashlib.sha256(text.encode()).hexdigest()


def backlinks(project):
    root = root_for(project)
    result = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if any(p.startswith(".") for p in relative.parts) or path.resolve() != path:
            continue
        if not path.is_file() or path.stat().st_size > 4_000_000:
            continue
        text = path.read_text("utf-8-sig", errors="replace")
        targets = re.findall(r"\[\[([^#|\]\n]+)(?:[^\]\n]*)\]\]", text)
        result.append(
            {
                "source": relative.with_suffix("").as_posix(),
                "targets": sorted({t.strip().removesuffix(".md") for t in targets if t.strip()}),
            }
        )
    return result


def sync(db, project, direction):
    root = root_for(project)
    pid = project.project_id
    folder = root / "StoryForge" / pid
    if folder.resolve() != folder:
        raise ValueError("不支援連結目錄")
    writing = direction in ("to_vault", "bidirectional")
    reading = direction in ("to_graph", "bidirectional")
    exported = changed = synced = 0
    conflicts = []
    graph = NovelGraph()
    if writing:
        folder.mkdir(parents=True, exist_ok=True)
    nodes = db.query(GraphNodeDB).filter_by(project_id=pid, is_deleted=False).all()
    for node in nodes:
        key = stamp(node.id)[:24]
        path = folder / (key + ".md")
        if path.resolve() != path or path.is_symlink():
            raise ValueError("不支援連結檔案")
        title = "# " + node.name.replace("\n", " ") + "\n\n"
        content = title + (node.description or "")
        marker = "<!-- storyforge:" + key + ":"

        def render():
            return marker + stamp(content) + " -->\n" + content

        if not path.exists():
            if writing:
                with path.open("x", encoding="utf8", newline="\n") as out:
                    out.write(render())
                exported += 1
                synced += 1
            continue
        if not path.is_file() or path.stat().st_size > 4_000_000 or path.stat().st_nlink != 1:
            conflicts.append(node.id)
            continue
        raw = path.read_text("utf8")
        header, _, note = raw.partition("\n")
        if not header.startswith(marker) or not header.endswith(" -->"):
            conflicts.append(node.id)
            continue
        previous = header[len(marker) : -4]
        if note == content and previous == stamp(content):
            synced += 1
            continue
        if note != content:
            if previous == stamp(content) and reading and note.startswith(title):
                node.description = note[len(title) :]
                content = note
                graph.log_event(
                    db, pid, None, "UPDATE", "node", node.id, {"name": node.name, "origin": "vault"}
                )
                changed += 1
            elif previous == stamp(note) and writing:
                exported += 1
            else:
                conflicts.append(node.id)
                continue
        if reading or writing:
            # Refuse to replace a note if the editor changed it during this scan.
            if path.read_text("utf8") != raw:
                raise ValueError("同步期間文件已變動，請重試")
            import tempfile

            with tempfile.NamedTemporaryFile(
                "w", dir=folder, encoding="utf8", newline="\n", delete=False
            ) as out:
                out.write(render())
            Path(out.name).replace(path)
            synced += 1
    result = dict(total_nodes=len(nodes), synced_count=synced, conflicts=conflicts)
    if writing:
        result["to_vault"] = {"synced": exported}
    if reading:
        result["to_graph"] = {"updated": changed}
    return result
