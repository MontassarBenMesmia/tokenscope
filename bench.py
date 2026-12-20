"""Closed-loop streaming benchmarks for local OpenAI-compatible inference."""

import argparse, concurrent.futures as cf, json, math, platform, random, shutil, subprocess, threading, time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import requests
import psutil

clock = time.perf_counter
ROOT = Path(__file__).resolve().parent


def percentile(values, q):
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    i = (len(v) - 1) * q
    return round(v[int(i)] + (v[math.ceil(i)] - v[int(i)]) * (i - int(i)), 3)


def parse(lines, start):
    chunks = []
    usage = None
    finish = None
    for raw in lines:
        now = clock()
        if now - start > 120:
            raise TimeoutError
        if not raw.startswith(b"data:"):
            continue
        line = raw[5:].strip()
        if line == b"[DONE]":
            break
        obj = json.loads(line)
        if "error" in obj:
            raise ValueError("stream error")
        usage = obj.get("usage") or usage
        for choice in obj.get("choices", []):
            finish = choice.get("finish_reason") or finish
            text = choice["delta"].get("content")
            if text:
                chunks.append((now, text))
    else:
        raise ValueError("truncated stream")
    if not chunks or not usage or not usage["completion_tokens"]:
        raise ValueError("missing usage or text")
    n = usage["completion_tokens"]
    first, last = chunks[0][0], chunks[-1][0]
    return dict(
        text="".join(t for _, t in chunks),
        tokens=n,
        prompt_tokens=usage["prompt_tokens"],
        ttft_ms=round((first - start) * 1000, 3),
        itl_ms=round(1000 * (last - first) / (n - 1), 3)
        if n > 1 and len(chunks) > 1
        else None,
        chunks=len(chunks),
        finish=finish,
    )


def request(base, model, item):
    i, (prompt, key) = item
    if key is not None:
        prompt = (
            "Give only the answer, without explanations or punctuation at the end. "
            + prompt
        )
    payload = dict(
        model=model,
        messages=[dict(role="user", content=prompt)],
        stream=True,
        stream_options={"include_usage": True},
        max_tokens=24 if key else 64,
        temperature=0,
    )
    t = clock()
    try:
        with requests.post(
            base + "/v1/chat/completions", json=payload, stream=True, timeout=(5, 75)
        ) as r:
            r.raise_for_status()
            out = parse(r.iter_lines(chunk_size=None), t)
        out["correct"] = (
            out["text"].strip().casefold() == key.casefold() if key else None
        )
    except (
        ValueError,
        requests.RequestException,
        KeyError,
        TimeoutError,
        TypeError,
    ) as e:
        out = dict(error=type(e).__name__, correct=False if key else None)
    return dict(task=i, latency_ms=round(1000 * (clock() - t), 3), **out)


class Monitor:
    def __init__(self):
        self.stop = threading.Event()
        self.samples = []
        self.gpu = []

    def sample(self):
        psutil.cpu_percent()
        while not self.stop.wait(0.25):
            self.samples.append(
                [
                    round(clock() - self.start, 3),
                    psutil.cpu_percent(),
                    round(psutil.virtual_memory().used / 1048576),
                ]
            )

    def read_gpu(self):
        for line in self.proc.stdout:
            try:
                a, b = map(float, line.split(","))
                self.gpu.append([round(clock() - self.start, 3), a, b])
            except ValueError:
                continue

    def __enter__(self):
        self.start = clock()
        self.thread = threading.Thread(target=self.sample)
        self.thread.start()
        if shutil.which("nvidia-smi"):
            self.proc = subprocess.Popen(
                [
                    "nvidia-smi",
                    "-i",
                    "0",
                    "--query-gpu=utilization.gpu,memory.used",
                    "--format=csv,noheader,nounits",
                    "-lms",
                    "250",
                ],
                stdout=subprocess.PIPE,
                text=True,
            )
            self.reader = threading.Thread(target=self.read_gpu)
            self.reader.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        if hasattr(self, "proc"):
            self.proc.terminate()
            self.proc.wait()
            self.reader.join()


def summary(rows, seconds, rate):
    valid = [r for r in rows if "error" not in r]
    tokens = sum(r["tokens"] for r in valid)
    graded = [r["correct"] for r in rows if r["correct"] is not None]
    stats = dict(
        success=len(valid),
        requests=len(rows),
        seconds=round(seconds, 4),
        tokens=tokens,
        tps=round(tokens / seconds, 3),
        rps=round(len(valid) / seconds, 3),
        correct=sum(graded),
        graded=len(graded),
        usd_per_million=round(rate * seconds / 3600 * 1e6 / tokens, 4)
        if tokens
        else None,
    )
    for key in ("ttft_ms", "itl_ms", "latency_ms"):
        stats[key] = {
            "p" + str(q): percentile([r[key] for r in valid], q / 100)
            for q in (50, 95, 99)
        }
    return stats


def run(args):
    base = "http://127.0.0.1:" + str(args.port)
    tasks = list(enumerate(json.loads((ROOT / "tasks.json").read_text())))
    meta = dict(
        model=args.model,
        started=datetime.now(timezone.utc).isoformat(),
        platform=platform.system(),
        cpu=platform.processor() or platform.machine(),
        logical_cpu=psutil.cpu_count(),
        ram_mib=round(psutil.virtual_memory().total / 1048576),
        hourly_usd=args.hourly,
        repeats=args.repeats,
        engine=args.engine,
    )
    if shutil.which("nvidia-smi"):
        meta["gpu"] = subprocess.check_output(
            [
                "nvidia-smi",
                "-i",
                "0",
                "--query-gpu=name,driver_version",
                "--format=csv,noheader",
            ],
            text=True,
        ).strip()
    if Path("/proc/cpuinfo").exists():
        meta["cpu"] = next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            meta["cpu"],
        )
    if args.engine == "vllm":
        meta["version"] = requests.get(base + "/version", timeout=5).json()["version"]
    warm = request(base, args.model, (-1, ("Name a primary color.", None)))
    if "error" in warm:
        raise RuntimeError(warm)
    if args.engine == "ollama":
        meta["version"] = requests.get(base + "/api/version", timeout=5).json()[
            "version"
        ]
        model = next(
            m
            for m in requests.get(base + "/api/tags", timeout=5).json()["models"]
            if m["name"] == args.model
        )
        meta.update(
            digest=model["digest"], quant=model["details"]["quantization_level"]
        )
        meta["model_vram_bytes"] = requests.get(base + "/api/ps", timeout=5).json()[
            "models"
        ][0]["size_vram"]
    cases = tasks * args.repeats
    random.Random(1703).shuffle(cases)
    record = dict(meta=meta, warmup=warm, runs=[])
    dest = Path(args.out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    for workers in args.levels:
        with Monitor() as mon, cf.ThreadPoolExecutor(workers) as pool:
            start = clock()

            def dispatch(item):
                offset = clock() - start
                return dict(start_s=round(offset, 5), **request(base, args.model, item))

            rows = list(pool.map(dispatch, cases))
            elapsed = clock() - start
        stats = summary(rows, elapsed, args.hourly)
        for name, series in [("cpu", mon.samples), ("gpu", mon.gpu)]:
            stats[name + "_pct"] = (
                round(mean(a[1] for a in series), 1) if series else None
            )
            stats[name + "_mib"] = max((a[2] for a in series), default=None)
        print(args.model, workers, stats, flush=True)
        record["runs"].append(
            dict(
                concurrency=workers,
                summary=stats,
                host=mon.samples,
                gpu=mon.gpu,
                rows=rows,
            )
        )
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8"
        )
        tmp.replace(dest)
        if stats["success"] != len(rows):
            raise RuntimeError("Incomplete batch, see results")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine", choices=["ollama", "vllm", "llama.cpp"], default="ollama"
    )
    parser.add_argument("--port", type=int, default=11556)
    parser.add_argument("--model", required=True)
    parser.add_argument(
        "--levels", type=int, nargs="+", choices=range(1, 17), default=[1, 2, 4]
    )
    parser.add_argument("--repeats", type=int, choices=range(1, 101), default=2)
    parser.add_argument("--hourly", type=float, default=0.25)
    parser.add_argument("--out", required=True)
    run(parser.parse_args())
