"""Build the installable Jetfield archive from versioned assets."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument(
    "--output", type=Path, default=root / "deliverables/jetfield-san-andreas-v0.4.1.zip",
)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)

files = {
    root / "README.md": "README.md",
    root / "LICENSE": "LICENSE",
    root / "script/JetfieldSA.js": "cleo/JetfieldSA.js",
    root / "docs/fleet.png": "model-preview.png",
    root / "docs/lsia-route.png": "route-preview.png",
}
for path in sorted((root / "models").iterdir()):
    if path.suffix in {".dff", ".txd"}:
        files[path] = f"modloader/Jetfield SA/{path.name}"
for path in sorted((root / "liveries").glob("*/*.txd")):
    files[path] = f"optional-liveries/{path.relative_to(root / 'liveries').as_posix()}"

with ZipFile(args.output, "w", ZIP_DEFLATED, compresslevel=9) as archive:
    for path, destination in files.items():
        encoded_path = f"Jetfield San Andreas/{destination}"
        entry = ZipInfo(encoded_path)
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
print(f"{args.output.name} contains {len(files)} files")
