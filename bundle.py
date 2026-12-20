"""Build a portable, offline report with explicitly selected data files."""

import json
import shutil
from pathlib import Path

NAMES = {
    "q4": "Ollama · Qwen2.5 0.5B · Q4",
    "q8": "Ollama · Qwen2.5 0.5B · Q8",
    "qwen3": "Ollama · Qwen3 4B · Q4",
    "cpu": "vLLM · Qwen2.5 0.5B · FP32",
    "gpu": "llama.cpp · Qwen2.5 0.5B · Vulkan",
    "repeat": "llama.cpp · Vulkan repeat",
    "control": "llama.cpp · Qwen2.5 0.5B · CPU",
}


def bundle(target):
    target.mkdir(parents=True, exist_ok=True)
    for name in ["index.html", "app.js", "style.css"]:
        shutil.copyfile(Path("web") / name, target / name)
    shutil.copyfile("tasks.json", target / "tasks.json")
    data = []
    for key, title in NAMES.items():
        src = Path("results") / (key + ".json")
        if src.exists():
            shutil.copyfile(src, target / src.name)
            data.append(dict(title=title, path=src.name))
    if not data:
        raise ValueError("No results")
    (target / "runs.json").write_text(json.dumps(data), encoding="utf8")


if __name__ == "__main__":
    bundle(Path("runs/site"))
