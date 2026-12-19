#!/usr/bin/env python3
"""Whole-corpus consistency audit in ONE long-context request.

Bundles every matching file (no chunking, no RAG, no embeddings) and asks
SubQ Savant to find contradictions, stale rules and unowned gaps across the
entire corpus at once -- the class of bug that only exists *between*
documents, so retrieval over chunks systematically misses it.

Usage:
  SUBQ_API_KEY=... python3 savant_audit.py ./docs --instruction "Audit ..."
  python3 savant_audit.py ./docs --dry-run   # bundle only, print token estimate
"""
import argparse, json, os, pathlib, re, sys, time, urllib.request, urllib.error

TEXT_EXT = {".md", ".txt", ".swift", ".py", ".js", ".ts", ".json", ".yaml", ".yml", ".toml"}

def redact(t: str) -> str:
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[EMAIL]", t)
    t = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "[ID]", t)
    t = re.sub(r"sk-[A-Za-z0-9_-]{10,}", "[KEY]", t)
    return t

def bundle(root: pathlib.Path, max_files: int) -> str:
    files = [p for p in sorted(root.rglob("*"))
             if p.is_file() and p.suffix in TEXT_EXT and "DerivedData" not in str(p)]
    files = sorted(files, key=lambda p: -p.stat().st_size)[:max_files]
    parts = []
    for p in sorted(files):
        parts.append(f"\n===== FILE: {p.relative_to(root)} =====\n"
                     + redact(p.read_text(errors="replace")))
    return "".join(parts), len(files)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--instruction", default=(
        "Audit this entire corpus in one pass. Report, with file + quote evidence: "
        "1) rules that contradict each other across documents; 2) stale rules "
        "superseded by newer ones; 3) responsibilities nobody owns; "
        "4) a fix list ranked by impact. Do not invent anything not in the text."))
    ap.add_argument("--max-files", type=int, default=60)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default="audit-report.md")
    args = ap.parse_args()

    body, n = bundle(pathlib.Path(args.root), args.max_files)
    prompt = args.instruction + "\n" + body
    print(f"bundled {n} files, {len(prompt)} chars (~{len(prompt)//3} tokens est.)")
    if args.dry_run:
        return 0

    key = os.environ.get("SUBQ_API_KEY", "")
    if not key:
        print("SUBQ_API_KEY not set", file=sys.stderr); return 2
    base = os.environ.get("SUBQ_BASE_URL", "https://api.subq.ai/v1").rstrip("/")
    payload = json.dumps({
        "model": os.environ.get("SUBQ_MODEL", "subq-savant-1.4"),
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 60000, "reasoning_effort": "low",
        "stream": True, "stream_options": {"include_usage": True},
    }).encode()
    req = urllib.request.Request(base + "/chat/completions", data=payload, headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + key})
    t0, chunks, usage = time.time(), [], {}
    try:
        with urllib.request.urlopen(req, timeout=1200) as r:
            for raw in r:
                line = raw.decode(errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except Exception:
                    continue
                if ev.get("usage"):
                    usage = ev["usage"]
                for ch in ev.get("choices", []):
                    d = ch.get("delta") or ch.get("message") or {}
                    if d.get("content"):
                        chunks.append(d["content"])
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}", file=sys.stderr)
        return 1
    report = "".join(chunks)
    pathlib.Path(args.out).write_text(
        f"# Savant whole-corpus audit\n\n{round(time.time()-t0,1)}s · usage={json.dumps(usage)}\n\n{report}\n")
    print(f"wrote {args.out} ({len(report)} chars) usage={usage}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
