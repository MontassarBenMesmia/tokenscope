"""Render the recorded measurements as portable Markdown tables."""

from pathlib import Path
import json
from bundle import NAMES


def tables():
    lines = [
        "## Recorded measurements",
        "",
        "Each row covers 32 requests. Timing values are milliseconds. Cost is hypothetical USD per million output tokens.",
        "",
        "| Run | Clients | Tokens/s | Req/s | Exact match | TTFT p50 / p95 / p99 | ITL p50 / p95 / p99 | End-to-end p50 / p95 / p99 | Cost |",
        "|---|---:|---:|---:|---:|---|---|---|---:|",
    ]
    host = [
        "",
        "## Host observations",
        "",
        "CPU and GPU utilization are means. Memory is the peak sampled usage in MiB. A dash indicates no sample.",
        "",
        "| Run | Clients | CPU % | RAM | GPU % | VRAM |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, name in NAMES.items():
        p = Path("results") / (key + ".json")
        record = json.loads(p.read_text(encoding="utf8"))
        for row in record["runs"]:
            s = row["summary"]

            def times(k):
                return " / ".join(
                    str(round(s[k][q], 1)) if s[k][q] is not None else "—"
                    for q in ("p50", "p95", "p99")
                )

            prefix = f"| [{name}]({p.as_posix()}) | {row['concurrency']} | "
            lines.append(
                prefix
                + f"{s['tps']} | {s['rps']} | {s['correct']}/{s['graded']} | {times('ttft_ms')} | {times('itl_ms')} | {times('latency_ms')} | {s['usd_per_million']} |"
            )
            host.append(
                prefix
                + " | ".join(
                    str(s[k]) if s[k] is not None else "—"
                    for k in ("cpu_pct", "cpu_mib", "gpu_pct", "gpu_mib")
                )
                + " |"
            )
    return "\n".join(lines + host) + "\n"


if __name__ == "__main__":
    doc = Path("REPORT.md")
    prefix = doc.read_text(encoding="utf8").split("## Recorded measurements")[0]
    doc.write_text(prefix + tables(), encoding="utf8")
