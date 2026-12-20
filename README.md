# TokenScope

[![CI](https://github.com/MontassarBenMesmia/tokenscope/actions/workflows/check.yml/badge.svg)](https://github.com/MontassarBenMesmia/tokenscope/actions/workflows/check.yml)
[![vLLM](https://github.com/MontassarBenMesmia/tokenscope/actions/workflows/deploy.yml/badge.svg)](https://github.com/MontassarBenMesmia/tokenscope/actions/workflows/deploy.yml)

**[Explore the dashboard](https://montassarbenmesmia.github.io/tokenscope/) · [Read the measurements](REPORT.md) · [Inspect the prompts](tasks.json)**

How much throughput can you buy with concurrency before chat starts feeling slow? TokenScope measures streamed responses from real model servers, grades short answers and keeps the raw text so you can investigate individual failures.

On a laptop CPU, increasing Ollama's Qwen2.5 0.5B Q4 load from one to four clients raised throughput from 63.6 to 81.4 output tokens/s. First-text p95 increased from 147 to 268 ms. The larger Qwen3 4B model scored better on this small test, with substantially lower throughput. See the report for hardware, model hashes, run variability and limits.

![Performance dashboard showing four concurrent clients](dashboard.png)

## Explore without downloading models

Use the hosted dashboard or serve the bundled results locally with Python 3.12 from the repository root.

    python bundle.py
    python -m http.server 8088 --bind 127.0.0.1 --directory runs/site

Alternatively, containerize the viewer with Docker.

    docker build -t tokenscope .
    docker run --rm -p 127.0.0.1:8088:8080 tokenscope

Visit http://127.0.0.1:8088 and switch between runtimes and client counts. Expand requests to inspect errors or change the assumed hourly rate. The browser reads static JSON. There are no hosted inference credentials or external analytics.

## Reproduce the benchmark

Use Python 3.12 in a virtual environment. Install dependencies with `python -m pip install -r requirements.txt`. Run one server profile at a time. Model pulls require network access and disk space. Results go under runs/ to preserve published measurements.

### Ollama

    docker compose --profile baseline up -d ollama
    docker compose exec ollama ollama pull qwen2.5:0.5b
    docker compose exec ollama ollama pull qwen2.5:0.5b-instruct-q8_0
    docker compose exec ollama ollama pull qwen3:4b-instruct
    python bench.py --model qwen2.5:0.5b --out runs/q4.json
    python bench.py --model qwen2.5:0.5b-instruct-q8_0 --out runs/q8.json
    python bench.py --model qwen3:4b-instruct --out runs/qwen3.json
    docker compose --profile baseline down

The published Ollama runs used the native Windows CPU build 0.40.22. To repeat with that build set OLLAMA_HOST=127.0.0.1:11556, OLLAMA_NUM_PARALLEL=4, OLLAMA_CONTEXT_LENGTH=1024, OLLAMA_MAX_LOADED_MODELS=1 and OLLAMA_NO_CLOUD=true before running `ollama serve`. Use native pulls against that host. Check the digests in results/ because tags can move.

### vLLM CPU

Use an x86 Linux Docker host with AVX support. The [validated run](https://github.com/MontassarBenMesmia/tokenscope/actions/runs/50664842276) used four logical CPUs and about 16 GiB of RAM. The Compose file pins the inference image and model revision. The GitHub workflow can also be run manually.

    docker compose --profile cpu up -d vllm
    python smoke.py
    python bench.py --engine vllm --port 18080 --model qwen-cpu --out runs/cpu.json
    docker compose --profile cpu down

Both servers expose OpenAI-compatible chat completions. For example, from a POSIX shell with vLLM running:

    curl -N http://127.0.0.1:18080/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"qwen-cpu","messages":[{"role":"user","content":"What is 2+2?"}],"stream":true,"stream_options":{"include_usage":true},"max_tokens":16}'

### GPU offload experiment

Download the matching [llama.cpp b13550 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13550). Run `llama-server --list-devices` and select your NVIDIA device. Supply the Q4 GGUF model file from your local Ollama model directory. Check its SHA-256 against results/gpu.json. On this laptop the RTX 4050 was Vulkan1.

    python accelerate.py --server llama-server.exe --file path/to/model.gguf --device Vulkan1 --build b13550

This runs a local server on port 18087, tests GPU offload, shuts it down and repeats with zero offloaded layers. To check variability, repeat with `--output runs/repeat`. Keep these unauthenticated development endpoints on loopback and away from untrusted browser sessions.

## Development

    python -m unittest discover -s tests -v

The suite checks streaming, timeout handling, transport failures, percentiles, costs, grading, saved results and a loopback HTTP fixture. For an optional UI test install Playwright for Python, have Microsoft Edge available and run `python tests/browser.py http://127.0.0.1:8088/ preview.png`. CI tests the Docker dashboard and publishes the static bundle. The separate vLLM workflow deploys, streams, uploads an artifact and tears down the server.

To display a new run, copy its JSON into results/ and register its filename stem and label in bundle.py before rebuilding. Review responses for sensitive text before publishing. The included prompts are synthetic.
