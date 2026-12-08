#!/usr/bin/env python3
"""
generate_sheet_api.py — Universal Zero-Dependency Image Relay Caller for Pixel Cursor Sheets

Works with ANY third-party or official image generation relay (OpenAI-compatible / NewAPI / OneAPI /
OpenRouter / custom proxy / Gemini native) configured via project `.env` or environment variables!

Environment variables (.env in project root or shell):
  IMAGE_API_BASE_URL = https://your-relay.example.com/v1
  IMAGE_API_KEY      = sk-...
  IMAGE_MODEL        = gpt-image-1          (or gemini-2.5-flash-image, nano-banana, etc.)
  IMAGE_API_MODE     = auto                 (auto | openai_images | openai_chat | gemini)
  IMAGE_SIZE         = 1536x1024

Usage:
  python generate_sheet_api.py --prompt prompts/sheet1.txt --out raw_sheets/sheet1.png --ref assets/ref_orig.png
  python generate_sheet_api.py --prompt prompts/sheet2.txt --out raw_sheets/sheet2.png --ref raw_sheets/sheet1.png assets/ref_orig.png
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import ssl
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def load_dotenv(start_dir: Path) -> dict[str, str]:
    env = dict(os.environ)
    for candidate in (start_dir / ".env", start_dir.parent / ".env", Path.cwd() / ".env"):
        if candidate.is_file():
            for raw in candidate.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in env:
                    env[k] = v
            break
    return env


def guess_mime(path: Path) -> str:
    mt, _ = mimetypes.guess_type(str(path))
    return mt or "image/png"


def download_url(url: str, out_path: Path, timeout: int = 120) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": "PixelCursorStudio/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) > 512:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
        return True
    return False


def extract_image_from_text(text: str, out_path: Path) -> bool:
    m = re.search(r"data:image/[a-zA-Z0-9+.-]+;base64,([A-Za-z0-9+/=\s]+)", text)
    if m:
        b64 = re.sub(r"\s+", "", m.group(1))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(b64))
        return True
    m = re.search(r"!\[[^\]]*\]\((https?://[^)\s]+)\)", text)
    if m and download_url(m.group(1), out_path):
        return True
    m = re.search(r"(https?://[^\s\)\"'<>]+\.(?:png|jpg|jpeg|webp)(?:\?[^\s\)\"'<>]*)?)", text, re.I)
    if m and download_url(m.group(1), out_path):
        return True
    return False


def call_openai_images(base_url: str, api_key: str, model: str, prompt: str, refs: list[Path], size: str, out_path: Path) -> bool:
    headers = {"Authorization": f"Bearer {api_key}"}
    if refs:
        boundary = f"----PixelCursorBoundary{uuid.uuid4().hex}"
        body = bytearray()

        def add_field(name: str, value: str):
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
            body.extend(value.encode("utf-8"))
            body.extend(b"\r\n")

        add_field("model", model)
        add_field("prompt", prompt)
        add_field("size", size)
        field_name = "image[]" if len(refs) > 1 else "image"
        for ref in refs:
            mime = guess_mime(ref)
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{ref.name}"\r\n'.encode())
            body.extend(f"Content-Type: {mime}\r\n\r\n".encode())
            body.extend(ref.read_bytes())
            body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode())
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        url = f"{base_url}/images/edits"
        req = urllib.request.Request(url, data=bytes(body), headers=headers, method="POST")
    else:
        payload = json.dumps({"model": model, "prompt": prompt, "size": size}).encode("utf-8")
        headers["Content-Type"] = "application/json"
        url = f"{base_url}/images/generations"
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")

    with urllib.request.urlopen(req, timeout=240) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    items = data.get("data") or []
    if not items:
        return False
    first = items[0]
    if first.get("b64_json"):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(first["b64_json"]))
        return True
    if first.get("url"):
        return download_url(first["url"], out_path)
    return False


def call_openai_chat(base_url: str, api_key: str, model: str, prompt: str, refs: list[Path], out_path: Path) -> bool:
    content = [{"type": "text", "text": prompt}]
    for ref in refs:
        b64 = base64.b64encode(ref.read_bytes()).decode("ascii")
        mime = guess_mime(ref)
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=240) as resp:
        raw = resp.read().decode("utf-8", errors="replace")

    # Handle SSE streams returned by some relays even when stream=False
    if re.search(r"(?m)^data:\s*", raw):
        acc = []
        for line in raw.splitlines():
            line = line.strip()
            if not line.startswith("data:"):
                continue
            chunk_str = line[5:].strip()
            if not chunk_str or chunk_str == "[DONE]":
                continue
            try:
                chunk = json.loads(chunk_str)
                ch = (chunk.get("choices") or [{}])[0]
                delta = (ch.get("delta") or {}).get("content") or (ch.get("message") or {}).get("content") or ""
                if isinstance(delta, str):
                    acc.append(delta)
            except json.JSONDecodeError:
                pass
        return extract_image_from_text("".join(acc), out_path)

    data = json.loads(raw)
    msg = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
    if isinstance(msg, list):
        msg = "\n".join(str(p.get("text") or p.get("image_url", {}).get("url") or "") for p in msg if isinstance(p, dict))
    return extract_image_from_text(str(msg), out_path)


def call_gemini_native(base_url: str, api_key: str, model: str, prompt: str, refs: list[Path], out_path: Path) -> bool:
    parts = [{"text": prompt}]
    for ref in refs:
        b64 = base64.b64encode(ref.read_bytes()).decode("ascii")
        parts.append({"inlineData": {"mimeType": guess_mime(ref), "data": b64}})

    payload = json.dumps({
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
    }).encode("utf-8")

    clean_base = base_url.rstrip("/")
    if not clean_base.endswith("/v1beta") and not clean_base.endswith("/v1"):
        clean_base += "/v1beta"
    url = f"{clean_base}/models/{model}:generateContent?key={api_key}"
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    for cand in data.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(base64.b64decode(inline["data"]))
                return True
    return False


def main():
    p = argparse.ArgumentParser(description="Universal Image Relay Generator for Pixel Cursor Sheets")
    p.add_argument("--prompt", required=True, help="Path to prompt text file")
    p.add_argument("--out", required=True, help="Output PNG path")
    p.add_argument("--ref", nargs="*", default=[], help="Reference image path(s) (e.g., sheet1 + original ref)")
    p.add_argument("--model", default=None, help="Override IMAGE_MODEL")
    p.add_argument("--size", default=None, help="Override IMAGE_SIZE (default 1536x1024)")
    p.add_argument("--mode", default=None, choices=["auto", "openai_images", "openai_chat", "gemini"])
    args = p.parse_args()

    prompt_path = Path(args.prompt).resolve()
    out_path = Path(args.out).resolve()
    refs = [Path(r).resolve() for r in args.ref]

    env = load_dotenv(prompt_path.parent)
    base_url = env.get("IMAGE_API_BASE_URL", "").strip().rstrip("/")
    api_key = env.get("IMAGE_API_KEY", "").strip()
    model = (args.model or env.get("IMAGE_MODEL", "gpt-image-1")).strip()
    size = (args.size or env.get("IMAGE_SIZE", "1536x1024")).strip()
    mode = (args.mode or env.get("IMAGE_API_MODE", "auto")).strip().lower()

    if not base_url or not api_key:
        raise SystemExit(
            "Missing IMAGE_API_BASE_URL or IMAGE_API_KEY!\n"
            "Create a `.env` file in your project root:\n"
            "  IMAGE_API_BASE_URL=https://your-relay.example.com/v1\n"
            "  IMAGE_API_KEY=sk-your-key\n"
            "  IMAGE_MODEL=gpt-image-1\n"
        )

    prompt = prompt_path.read_text(encoding="utf-8").strip()
    ssl._create_default_https_context = ssl.create_default_context

    ok = False
    if mode == "gemini" or (mode == "auto" and "generativelanguage.googleapis.com" in base_url):
        print(f"[relay] Calling Gemini native ({model}) -> {out_path.name}")
        ok = call_gemini_native(base_url, api_key, model, prompt, refs, out_path)
    elif mode == "openai_chat":
        print(f"[relay] Calling OpenAI chat-completions ({model}) -> {out_path.name}")
        ok = call_openai_chat(base_url, api_key, model, prompt, refs, out_path)
    elif mode == "openai_images":
        print(f"[relay] Calling OpenAI images API ({model}) -> {out_path.name}")
        ok = call_openai_images(base_url, api_key, model, prompt, refs, size, out_path)
    else:
        print(f"[relay] Auto mode ({model}) trying /images API first -> {out_path.name}")
        try:
            ok = call_openai_images(base_url, api_key, model, prompt, refs, size, out_path)
        except (urllib.error.HTTPError, urllib.error.URLError, Exception) as exc:
            print(f"[relay] /images endpoint returned ({exc}); falling back to /chat/completions...")
        if not ok:
            ok = call_openai_chat(base_url, api_key, model, prompt, refs, out_path)

    if not ok or not out_path.exists():
        raise SystemExit(f"[relay] Failed to obtain image for {out_path}. Check your relay URL, model name, or IMAGE_API_MODE.")
    print(f"[OK] Saved sprite sheet -> {out_path} ({out_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
