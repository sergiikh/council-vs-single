"""Download MathArena's published ArXivMath model outputs (Hugging Face, CC BY-SA 4.0) into data/raw/.

Revisions are pinned in data_manifest.json, so the analysis sees exactly the files it was run on.
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "data_manifest.json").read_text())
out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/raw")
out.mkdir(parents=True, exist_ok=True)
for month, sha in MANIFEST.items():
    repo = f"MathArena/arxivmath-{month}_outputs"
    tree = json.load(urllib.request.urlopen(f"https://huggingface.co/api/datasets/{repo}/tree/{sha}/data"))
    for f in tree:
        dst = out / f"{month}_{Path(f['path']).name}"
        if not dst.exists():
            print("get", repo, f["path"], f"{f['size'] / 1e6:.0f} MB")
            urllib.request.urlretrieve(f"https://huggingface.co/datasets/{repo}/resolve/{sha}/{f['path']}", dst)
