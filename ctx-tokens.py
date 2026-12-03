#!/usr/bin/env python3
"""Print the current Claude Code context usage as e.g. "102k/1M".

Used as a Starship custom module inside cship (see starship.toml).
cship only passes percentages via env vars, so the exact token count is
read from the session transcript: the last main-thread assistant message's
input + cache_creation + cache_read tokens. Runs locally; no API calls.
"""
import json
import os
import sys
from pathlib import Path

TAIL_BYTES = 512 * 1024


def fmt(n: int) -> str:
    if n >= 1_000_000:
        return f'{n / 1_000_000:.1f}'.rstrip('0').rstrip('.') + 'M'
    if n >= 1000:
        return f'{n // 1000}k'
    return str(n)


def find_transcript(session_id: str) -> Path | None:
    base = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / 'projects'
    matches = list(base.glob(f'*/{session_id}.jsonl'))
    return max(matches, key=lambda p: p.stat().st_mtime) if matches else None


def last_usage(path: Path) -> int | None:
    with path.open('rb') as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - TAIL_BYTES))
        lines = f.read().decode('utf-8', errors='replace').splitlines()
    for line in reversed(lines):
        if '"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue  # first line may be cut off by the tail read
        if d.get('type') != 'assistant' or d.get('isSidechain'):
            continue
        u = (d.get('message') or {}).get('usage') or {}
        total = sum(int(u.get(k) or 0) for k in (
            'input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))
        if total:
            return total
    return None


def main() -> None:
    sid = os.environ.get('CSHIP_SESSION_ID', '').strip()
    if not sid:
        return
    try:
        path = find_transcript(sid)
        tokens = last_usage(path) if path else None
    except OSError:
        return
    if tokens is None:
        return
    sys.stdout.write(f'{fmt(tokens)}/{fmt(context_size(tokens))}')


def context_size(tokens: int) -> int:
    """cship does not pass the window size, so infer 200k vs 1M."""
    model = (os.environ.get('CSHIP_MODEL_ID', '') + ' ' + os.environ.get('CSHIP_MODEL', '')).lower()
    if '[1m]' in model or '1m context' in model:
        return 1_000_000
    if tokens > 200_000:
        return 1_000_000
    # tokens / used% gives the window size; pick the closer of 200k and 1M
    try:
        pct = float(os.environ.get('CSHIP_CONTEXT_PCT', '') or 0)
    except ValueError:
        pct = 0
    if pct > 0:
        implied = tokens * 100 / pct
        return 1_000_000 if implied > (200_000 * 1_000_000) ** 0.5 else 200_000
    return 200_000



if __name__ == '__main__':
    main()
