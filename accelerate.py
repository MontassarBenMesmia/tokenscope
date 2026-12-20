"""Paired CPU and GPU measurements using one GGUF and the same llama.cpp binary."""

import argparse, hashlib, json, subprocess, time, sys
from pathlib import Path
import requests


def measure(opts, device, label, digest):
    cmd = [
        opts.server,
        "-m",
        opts.file,
        "-c",
        "4096",
        "-np",
        "4",
        "--port",
        "18087",
        "--host",
        "127.0.0.1",
        "--alias",
        "qwen-q4",
        "--device",
        device,
        "-ngl",
        "0" if device == "none" else "99",
    ]
    out = Path(opts.output) / (label + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    with (out.with_suffix(".log")).open("w") as log:
        server = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(90):
                if server.poll() is not None:
                    raise RuntimeError("Server exited, check log")
                try:
                    if requests.get("http://127.0.0.1:18087/health", timeout=2).ok:
                        break
                except requests.RequestException:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Model startup timed out")
            subprocess.run(
                [
                    sys.executable,
                    "bench.py",
                    "--engine",
                    "llama.cpp",
                    "--port",
                    "18087",
                    "--model",
                    "qwen-q4",
                    "--out",
                    str(out),
                ],
                check=True,
            )
            data = json.loads(out.read_text(encoding="utf8"))
            data["meta"].update(
                device=device, gguf_sha256=digest, quant="Q4_K_M", version=opts.build
            )
            out.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
            )
        finally:
            if server.poll() is None:
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("server", "file", "device", "build"):
        parser.add_argument("--" + k, required=True)
    parser.add_argument("--output", default="runs")
    opts = parser.parse_args()
    with open(opts.file, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    for device, label in [(opts.device, "gpu"), ("none", "control")]:
        measure(opts, device, label, digest)
