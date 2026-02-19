# Lana OS — Local Model Setup (No LM Studio)

## Files in this package
- `lana_lm_server.py` — The local model server (replaces LM Studio)
- `lana_lm_start.bat` — Double-click launcher for Windows
- `openclaw_lana_config.json` — OpenClaw config (already in your project)

---

## Step 1: Install dependencies

```bash
# CPU only (works on any machine):
pip install llama-cpp-python

# GPU (NVIDIA CUDA):
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
```

---

## Step 2: Edit the batch file

Open `lana_lm_start.bat` and change this line to your actual model path:

```bat
set MODEL_PATH=C:\models\lana-model.gguf
```

If you have a GPU, also change:
```bat
set GPU_LAYERS=35   ← number of layers on GPU, or -1 for all
```

---

## Step 3: Start the server

Double-click `lana_lm_start.bat`  
OR run in terminal:

```bash
python lana_lm_server.py --model "C:\models\lana-model.gguf" --gpu-layers 35
```

Wait for: **"✓ Model loaded!"** — then it's ready.

---

## Step 4: Configure OpenClaw

In OpenClaw → Agents → main → Overview:

| Setting | Value |
|---------|-------|
| Provider | openai |
| Base URL | `http://127.0.0.1:1234/v1` |
| API Key | `local` |
| Model | (auto-detected from filename) |

---

## The three entities

```
You (Prinze)
     │
     ▼
┌─────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│   Claude    │────▶│    OpenClaw      │────▶│  lana_lm_server.py  │
│  (claude.ai)│     │  (agent layer)   │     │  (local GGUF model) │
└─────────────┘     └──────────────────┘     └─────────────────────┘
      ↑ primary intelligence   ↑ automation        ↑ offline/local voice
```

---

## Troubleshooting

**"Model file not found"** → Check the path in `lana_lm_start.bat`

**Slow generation** → Add `--gpu-layers 35` or higher (requires CUDA)

**Port already in use** → Change `PORT=1234` to another port, and update OpenClaw config to match

**llama-cpp-python install fails on Windows** → Try:
```bash
pip install llama-cpp-python --prefer-binary
```
