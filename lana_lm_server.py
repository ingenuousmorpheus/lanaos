#!/usr/bin/env python3
"""
lana_lm_server.py  —  Lana OS Local Model Server
=================================================
Runs a local GGUF model via llama-cpp-python and serves it on
http://127.0.0.1:1234/v1  (OpenAI-compatible API)

This is a DROP-IN REPLACEMENT for LM Studio.
OpenClaw connects to it exactly the same way.

INSTALL DEPENDENCIES:
    pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

    For GPU (CUDA):
    pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121

USAGE:
    python lana_lm_server.py --model "C:/path/to/model.gguf"
    python lana_lm_server.py --model "C:/path/to/model.gguf" --port 1234 --gpu-layers 35
    python lana_lm_server.py --model "C:/path/to/model.gguf" --gpu-layers -1  # all layers on GPU

OPENCLAW CONFIG (already in openclaw_lana_config.json):
    base_url: http://127.0.0.1:1234/v1
    api_key:  local
"""

import argparse
import json
import time
import uuid
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

# ── Check for llama-cpp-python ──────────────────────────────────────────────
try:
    from llama_cpp import Llama
except ImportError:
    print("""
  ╔══════════════════════════════════════════════════════════╗
  ║  ERROR: llama-cpp-python not installed                   ║
  ║                                                          ║
  ║  Install it with:                                        ║
  ║    pip install llama-cpp-python                          ║
  ║                                                          ║
  ║  For GPU (CUDA) support:                                 ║
  ║    pip install llama-cpp-python \\                        ║
  ║      --extra-index-url \\                                 ║
  ║      https://abetlen.github.io/llama-cpp-python/whl/cu121║
  ╚══════════════════════════════════════════════════════════╝
""")
    sys.exit(1)

# ── Global model instance ────────────────────────────────────────────────────
llm = None
MODEL_NAME = "lana-local-model"

# ── OpenAI-compatible response builders ─────────────────────────────────────

def make_chat_response(content, model_name, finish_reason="stop"):
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model_name,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content
                },
                "finish_reason": finish_reason
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }
    }

def make_stream_chunk(delta_content, model_name, finish_reason=None):
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model_name,
        "choices": [
            {
                "index": 0,
                "delta": {"content": delta_content} if delta_content else {},
                "finish_reason": finish_reason
            }
        ]
    }

def make_models_response(model_name):
    return {
        "object": "list",
        "data": [
            {
                "id": model_name,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "lana-os"
            }
        ]
    }

# ── Convert messages to prompt ───────────────────────────────────────────────

def messages_to_prompt(messages):
    """Convert OpenAI-style messages to a flat prompt string"""
    parts = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            parts.append(f"<|system|>\n{content}")
        elif role == "user":
            parts.append(f"<|user|>\n{content}")
        elif role == "assistant":
            parts.append(f"<|assistant|>\n{content}")
    parts.append("<|assistant|>")
    return "\n".join(parts)

# ── HTTP Handler ─────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        # Custom logging — show requests cleanly
        print(f"  [{self.log_date_time_string()}] {fmt % args}")

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_sse_chunk(self, data):
        line = f"data: {json.dumps(data)}\n\n".encode("utf-8")
        self.wfile.write(line)
        self.wfile.flush()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/v1/models", "/models"):
            self.send_json(make_models_response(MODEL_NAME))
        elif path == "/":
            self.send_json({"status": "Lana OS Local Model Server running", "model": MODEL_NAME})
        else:
            self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path

        if path not in ("/v1/chat/completions", "/chat/completions"):
            self.send_json({"error": "Not found"}, 404)
            return

        # Read body
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.send_json({"error": "Invalid JSON"}, 400)
            return

        messages = data.get("messages", [])
        stream = data.get("stream", False)
        max_tokens = data.get("max_tokens", 512)
        temperature = data.get("temperature", 0.7)
        top_p = data.get("top_p", 0.95)

        if not messages:
            self.send_json({"error": "No messages provided"}, 400)
            return

        # Build prompt
        prompt = messages_to_prompt(messages)

        print(f"\n  → Generating (max_tokens={max_tokens}, temp={temperature})")

        try:
            if stream:
                # Streaming response
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()

                output = llm(
                    prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    stream=True,
                    stop=["<|user|>", "<|system|>"]
                )

                for chunk in output:
                    token = chunk["choices"][0].get("text", "")
                    if token:
                        self.send_sse_chunk(make_stream_chunk(token, MODEL_NAME))

                # Send final chunk
                self.send_sse_chunk(make_stream_chunk("", MODEL_NAME, finish_reason="stop"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

            else:
                # Non-streaming response
                output = llm(
                    prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    stop=["<|user|>", "<|system|>"]
                )
                content = output["choices"][0]["text"].strip()
                print(f"  ← Response: {content[:80]}{'...' if len(content) > 80 else ''}\n")
                self.send_json(make_chat_response(content, MODEL_NAME))

        except BrokenPipeError:
            pass
        except Exception as e:
            print(f"  ERROR during generation: {e}")
            try:
                self.send_json({"error": str(e)}, 500)
            except:
                pass

# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    global llm, MODEL_NAME

    parser = argparse.ArgumentParser(
        description="Lana OS Local Model Server — OpenAI-compatible, no LM Studio needed"
    )
    parser.add_argument(
        "--model", required=True,
        help='Path to your GGUF model file. E.g. "C:/models/lana.gguf"'
    )
    parser.add_argument(
        "--port", type=int, default=1234,
        help="Port to serve on (default: 1234, same as LM Studio)"
    )
    parser.add_argument(
        "--host", default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--gpu-layers", type=int, default=0,
        help="Number of layers to offload to GPU. Use -1 for all layers. (default: 0 = CPU only)"
    )
    parser.add_argument(
        "--ctx-size", type=int, default=4096,
        help="Context window size (default: 4096)"
    )
    parser.add_argument(
        "--threads", type=int, default=8,
        help="Number of CPU threads (default: 8)"
    )
    parser.add_argument(
        "--model-name", default=None,
        help="Override the model name shown in /v1/models (default: auto from filename)"
    )

    args = parser.parse_args()

    # Validate model path
    import os
    if not os.path.exists(args.model):
        print(f"\n  ERROR: Model file not found: {args.model}\n")
        sys.exit(1)

    # Set model name
    if args.model_name:
        MODEL_NAME = args.model_name
    else:
        MODEL_NAME = os.path.splitext(os.path.basename(args.model))[0]

    print()
    print("  ╔══════════════════════════════════════════════╗")
    print("  ║        Lana OS — Local Model Server          ║")
    print("  ╚══════════════════════════════════════════════╝")
    print()
    print(f"  Model:    {args.model}")
    print(f"  Name:     {MODEL_NAME}")
    print(f"  GPU Layers: {args.gpu_layers} ({'all' if args.gpu_layers == -1 else 'CPU only' if args.gpu_layers == 0 else str(args.gpu_layers) + ' layers on GPU'})")
    print(f"  Context:  {args.ctx_size} tokens")
    print(f"  Threads:  {args.threads}")
    print()
    print(f"  Loading model... (this may take 30-60 seconds)")
    print()

    try:
        llm = Llama(
            model_path=args.model,
            n_gpu_layers=args.gpu_layers,
            n_ctx=args.ctx_size,
            n_threads=args.threads,
            verbose=False
        )
    except Exception as e:
        print(f"  ERROR loading model: {e}")
        sys.exit(1)

    print(f"  ✓ Model loaded!")
    print()
    print(f"  Server:   http://{args.host}:{args.port}/v1")
    print(f"  Models:   http://{args.host}:{args.port}/v1/models")
    print()
    print("  OpenClaw Config:")
    print(f'    base_url: "http://{args.host}:{args.port}/v1"')
    print(f'    api_key:  "local"')
    print(f'    model:    "{MODEL_NAME}"')
    print()
    print("  Press Ctrl+C to stop")
    print()

    server = HTTPServer((args.host, args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.\n")
        server.shutdown()

if __name__ == "__main__":
    main()
