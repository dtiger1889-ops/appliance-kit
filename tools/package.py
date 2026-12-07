#!/usr/bin/env python3
"""Build the release ZIP: dist/appliance-kit.zip holding the appliance-kit/ folder.

Claude.ai's upload wants a ZIP whose top folder matches the skill name and contains
SKILL.md. Caches and test output are left out.
"""
import os
import pathlib
import zipfile
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ("appliance-kit",)
SKIP_DIRS = {"__pycache__", ".pytest_cache"}

def build(name, root=ROOT):
    root = pathlib.Path(root)
    src = root / "skill" / name
    if not (src / "SKILL.md").is_file():
        raise FileNotFoundError(f"SKILL.md missing from {src}")
    out = root / "dist" / f"{name}.zip"
    out.parent.mkdir(exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=out.parent, suffix=".zip.part")
    os.close(fd)
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
            for base, dirs, files in os.walk(src):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in sorted(files):
                    if fn.endswith(".pyc"):
                        continue
                    p = pathlib.Path(base) / fn
                    z.write(p, pathlib.Path(name) / p.relative_to(src))
        with zipfile.ZipFile(temp) as z:
            names = z.namelist()
        assert f"{name}/SKILL.md" in names, f"SKILL.md missing from {out.name}"
        os.replace(temp, out)
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    print(f"{out} ({len(names)} files)")
    return out


def main():
    for name in SKILLS:
        build(name)


if __name__ == "__main__":
    main()
