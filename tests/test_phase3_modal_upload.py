"""The exploratory Modal image must contain modules imported during startup."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "scripts/modal_phase3_opensanctions_explore.py"


def test_startup_imports_are_in_modal_upload():
    tree = ast.parse(ENTRY.read_text())
    upload = next(
        set(ast.literal_eval(node.value))
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "UPLOAD" for target in node.targets)
    )
    pending = [ENTRY]
    checked = set()
    while pending:
        path = pending.pop()
        if path in checked:
            continue
        checked.add(path)
        for node in ast.parse(path.read_text()).body:
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if node.module.startswith("scripts."):
                relative = node.module.replace(".", "/") + ".py"
            elif node.module.startswith("atlas."):
                relative = "src/" + node.module.replace(".", "/") + ".py"
            else:
                continue
            assert relative in upload, f"Remote startup import is absent from image: {relative}"
            if relative.startswith("scripts/"):
                pending.append(ROOT / relative)
