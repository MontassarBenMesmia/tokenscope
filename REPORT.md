# TokenScope performance study

**For short, latency-sensitive tasks on this laptop, start with Qwen2.5 Q4 and two clients.** That configuration delivered 75.4 output tokens/s with a 200 ms p95 time to first text. If answer quality matters more, Qwen3 4B deserves a trial on your own task set.

## What changed

- **Concurrency.** Moving Ollama Q4 from one to four clients increased aggregate throughput by 28% (63.6 to 81.4 tokens/s) while p95 time to first text rose by 82% (147 to 268 ms). Two clients captured most of that throughput gain.
- **Quantization.** On the same laptop at four clients, Qwen2.5 Q4_K_M delivered 81.4 tokens/s versus 41.0 for Q8_0. Both scored 10/24. This is one observation per setting. Background activity, including model downloads during local testing, and thermal conditions were uncontrolled.
- **Model choice.** At four clients, Qwen3 4B Q4 scored 22/24 at 21.6 tokens/s. Both model generation and size changed. This comparison cannot isolate the effect of parameter count.
- **GPU offload.** Two four-client Vulkan trials produced 39.6 and 135.2 tokens/s against 73.3 on CPU with the same GGUF and llama.cpp build. The direction reversed. Repeat with longer warmups and randomized run order before choosing a backend.
- **Portability.** The [vLLM Docker run](https://github.com/MontassarBenMesmia/tokenscope/actions/runs/50664842276) completed all 96 requests. Its Linux runner and FP32 weights differ from the laptop setup, so the results cannot establish a runtime ranking.

## Protocol

Seven runs across six configurations completed 672 measured streaming requests without transport failures. Each run started with one excluded warmup, followed by 1, 2 and 4 concurrent clients. Each level used 32 requests in a closed loop, two passes over 16 shuffled synthetic prompts. Twelve prompts per pass used exact matching after trimming and case folding. Four longer generations per pass contributed timing only. The 24 scores represent 12 distinct questions. A completed request can still give a wrong answer.

Ollama 0.40.22 ran on Windows with an Intel Core i7-12650H and 16 GiB RAM. The llama.cpp b13550 comparison used the same laptop with CPU or RTX 4050 Laptop GPU (6 GB) via Vulkan. vLLM ran on a GitHub Actions Linux CPU runner. See the linked JSON for machine metadata, responses and measurements. [Reproduction commands](README.md#reproduce-the-benchmark) and [prompt set](tasks.json) are included.

## Reading the tables

- TTFT starts before the HTTP request and ends at the first nonempty streamed text. End-to-end time includes receiving the complete response.
- Inter-token latency is estimated per request from the first and last text arrivals divided by output tokens minus one. Batched chunks obscure individual token timings. Single-token or single-chunk responses have no estimate.
- Percentiles use linear interpolation across requests. With only 32 observations per cell, p99 is close to the slowest response. These figures are exploratory and unsuitable as service guarantees.
- Throughput divides successful completion tokens or requests by elapsed batch time. CPU, RAM and NVIDIA readings cover the host, including unrelated processes. GPU activity during a CPU trial does not establish model offload.
- Cost assumes a hypothetical $0.25 per hour times elapsed hours divided by generated tokens and scaled to one million tokens. It excludes startup, idle capacity and electricity. Change the rate in the [dashboard](https://montassarbenmesmia.github.io/tokenscope/).

Run `python report.py` to rebuild the tables from the published records. Review the observations above separately after replacing any data.


## Recorded measurements

Each row covers 32 requests. Timing values are milliseconds. Cost is hypothetical USD per million output tokens.

| Run | Clients | Tokens/s | Req/s | Exact match | TTFT p50 / p95 / p99 | ITL p50 / p95 / p99 | End-to-end p50 / p95 / p99 | Cost |
|---|---:|---:|---:|---:|---|---|---|---:|
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 1 | 63.624 | 3.012 | 10/24 | 96.3 / 147.1 / 162.8 | 9.9 / 11.6 / 12.3 | 211.8 / 820.2 / 880.9 | 1.0915 |
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 2 | 75.393 | 3.569 | 10/24 | 126.2 / 199.6 / 227.7 | 15.5 / 29.7 / 34.6 | 271.3 / 1479.0 / 1788.1 | 0.9211 |
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 4 | 81.429 | 3.855 | 10/24 | 141.0 / 268.4 / 312.6 | 36.3 / 55.8 / 57.4 | 498.6 / 2817.3 / 2890.6 | 0.8528 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 1 | 22.14 | 1.067 | 10/24 | 279.4 / 596.4 / 727.2 | 19.7 / 42.6 / 67.9 | 562.5 / 2554.2 / 2813.4 | 3.1366 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 2 | 28.104 | 1.354 | 10/24 | 407.0 / 1177.5 / 1553.6 | 41.0 / 79.1 / 115.3 | 884.1 / 3962.4 / 4195.0 | 2.471 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 4 | 41.021 | 1.977 | 10/24 | 376.8 / 1272.5 / 1416.0 | 35.5 / 86.4 / 90.4 | 1181.1 / 5634.9 / 6359.3 | 1.6929 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 1 | 12.093 | 0.63 | 22/24 | 349.4 / 615.0 / 660.9 | 52.6 / 71.1 / 73.3 | 590.6 / 4808.5 / 4969.3 | 5.7426 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 2 | 16.409 | 0.855 | 22/24 | 232.1 / 544.1 / 577.7 | 86.5 / 116.7 / 129.2 | 746.1 / 7429.4 / 8396.0 | 4.2321 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 4 | 21.595 | 1.125 | 22/24 | 346.4 / 764.1 / 817.0 | 99.5 / 161.8 / 167.8 | 908.9 / 10732.5 / 10941.5 | 3.2158 |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 1 | 6.051 | 0.296 | 10/24 | 379.1 / 426.4 / 435.0 | 121.8 / 155.2 / 156.7 | 1088.3 / 10110.8 / 10191.6 | 11.4761 |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 2 | 10.84 | 0.53 | 10/24 | 520.1 / 631.5 / 722.9 | 120.6 / 171.1 / 175.4 | 1259.4 / 10824.6 / 11299.0 | 6.4062 |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 4 | 17.29 | 0.846 | 10/24 | 550.8 / 1090.2 / 1091.9 | 160.4 / 203.8 / 238.9 | 1398.3 / 12642.8 / 13122.5 | 4.0165 |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 1 | 69.328 | 3.424 | 12/24 | 34.3 / 800.6 / 3298.2 | 3.7 / 6.2 / 16.3 | 66.7 / 1023.9 / 3431.4 | 1.0017 |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 2 | 276.873 | 13.673 | 12/24 | 33.2 / 62.9 / 67.8 | 4.6 / 7.6 / 8.5 | 74.2 / 374.3 / 459.8 | 0.2508 |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 4 | 39.558 | 1.953 | 12/24 | 47.1 / 4366.7 / 8668.8 | 11.4 / 111.3 / 417.9 | 166.7 / 11032.7 / 11378.6 | 1.7555 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 1 | 132.997 | 6.568 | 12/24 | 33.7 / 88.3 / 89.6 | 5.2 / 6.5 / 7.7 | 84.6 / 405.1 / 496.6 | 0.5222 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 2 | 205.528 | 10.15 | 12/24 | 36.9 / 83.0 / 88.4 | 6.8 / 10.9 / 12.0 | 101.0 / 548.8 / 588.6 | 0.3379 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 4 | 135.182 | 6.676 | 12/24 | 51.3 / 1111.7 / 1225.7 | 11.9 / 254.2 / 398.7 | 148.4 / 2506.7 / 3137.4 | 0.5137 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 1 | 41.386 | 1.959 | 10/24 | 122.9 / 188.3 / 218.2 | 15.9 / 23.7 / 28.8 | 274.2 / 1359.5 / 1903.5 | 1.678 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 2 | 58.035 | 2.747 | 10/24 | 132.8 / 241.0 / 249.1 | 19.2 / 35.2 / 55.8 | 335.7 / 2108.5 / 2168.2 | 1.1966 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 4 | 73.321 | 3.471 | 10/24 | 161.5 / 257.0 / 365.9 | 40.6 / 64.9 / 67.3 | 502.0 / 3124.7 / 3307.5 | 0.9471 |

## Host observations

CPU and GPU utilization are means. Memory is the peak sampled usage in MiB. A dash indicates no sample.

| Run | Clients | CPU % | RAM | GPU % | VRAM |
|---|---:|---:|---:|---:|---:|
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 1 | 65.7 | 10245 | 0.0 | 0.0 |
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 2 | 69.9 | 10286 | 0.0 | 0.0 |
| [Ollama · Qwen2.5 0.5B · Q4](results/q4.json) | 4 | 68.9 | 10345 | 0.0 | 0.0 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 1 | 61.9 | 10862 | 28.7 | 168.0 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 2 | 62.2 | 10906 | 28.1 | 159.0 |
| [Ollama · Qwen2.5 0.5B · Q8](results/q8.json) | 4 | 65.9 | 10849 | 28.3 | 129.0 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 1 | 64.2 | 12609 | 0.0 | 0.0 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 2 | 67.8 | 12691 | 0.0 | 0.0 |
| [Ollama · Qwen3 4B · Q4](results/qwen3.json) | 4 | 74.7 | 12711 | 0.0 | 0.0 |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 1 | 52.4 | 7051 | — | — |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 2 | 52.6 | 7047 | — | — |
| [vLLM · Qwen2.5 0.5B · FP32](results/cpu.json) | 4 | 53.0 | 6696 | — | — |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 1 | 22.3 | 12911 | 25.1 | 472.0 |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 2 | 23.0 | 12920 | 69.7 | 472.0 |
| [llama.cpp · Qwen2.5 0.5B · Vulkan](results/gpu.json) | 4 | 33.1 | 14262 | 10.1 | 725.0 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 1 | 20.3 | 10983 | 66.9 | 606.0 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 2 | 22.6 | 10977 | 52.5 | 597.0 |
| [llama.cpp · Vulkan repeat](results/repeat.json) | 4 | 22.5 | 10897 | 33.8 | 605.0 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 1 | 94.6 | 14922 | 16.5 | 379.0 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 2 | 89.8 | 14083 | 18.5 | 413.0 |
| [llama.cpp · Qwen2.5 0.5B · CPU](results/control.json) | 4 | 86.3 | 13821 | 30.9 | 173.0 |
