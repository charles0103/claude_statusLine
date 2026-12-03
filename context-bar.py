#!/usr/bin/env python3
"""
Claude Code Status Line for Windows
Format:
  Model | Dir (branch) n | Ctx ▓▓░░░░░░░░ 28% 280k/1M
  5h ▓░░░░░░░ 2% (4:11) | 7d ▓▓░░░░░░ 24% (3d) | $1.23 · ⏱ 12m · +120/-8
"""

import sys
import json
import os
import subprocess
import re
from pathlib import Path
from datetime import datetime, timezone

# Force UTF-8 encoding for stdout to handle Unicode characters on Windows
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Windows-specific: CREATE_NO_WINDOW flag for subprocess
# This prevents console windows from flashing when running background scripts
if os.name == 'nt':
    CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW
else:
    CREATE_NO_WINDOW = 0

# ANSI Colors
RST = '\033[0m'
BLD = '\033[1m'
DIM = '\033[2m'
C_MODEL = '\033[38;5;141m'
C_DIR = '\033[38;5;75m'
C_BRANCH = '\033[38;5;114m'
C_DIRTY = '\033[38;5;208m'
C_BAR = '\033[38;5;75m'
C_BAR_E = '\033[38;5;238m'
C_TXT = '\033[38;5;252m'
C_SEP = '\033[38;5;240m'
C_OK = '\033[38;5;114m'
C_WARN = '\033[38;5;220m'
C_HIGH = '\033[38;5;208m'


def get_short_model(model_info: dict) -> str:
    """Return short model name, e.g. 'Opus5.5', 'Sonnet4.5[1m]'."""
    base_url = os.environ.get('ANTHROPIC_BASE_URL', '')
    if 'minimax' in base_url.lower():
        return 'MiniMax2.7'

    model_id = (model_info.get('id') or '').lower()
    display = model_info.get('display_name') or ''
    suffix = '[1m]' if '[1m]' in model_id or '1m' in display.lower() else ''

    # claude-opus-5-5 / claude-sonnet-4-5-20250929 / claude-3-5-haiku-...
    m = re.search(r'(opus|sonnet|haiku|fable)-(\d{1,2})(?!\d)(?:-(\d{1,2})(?!\d))?', model_id)
    if m:
        ver = m.group(2) + (f'.{m.group(3)}' if m.group(3) else '')
        return f'{m.group(1).capitalize()}{ver}{suffix}'
    m = re.search(r'(\d+)(?:-(\d))?-(opus|sonnet|haiku)', model_id)
    if m:
        ver = m.group(1) + (f'.{m.group(2)}' if m.group(2) else '')
        return f'{m.group(3).capitalize()}{ver}{suffix}'

    # Fallback: compact display_name ("Claude Opus 5.5" -> "Opus5.5")
    if display:
        name = re.sub(r'^claude\s*', '', display, flags=re.I)
        name = re.sub(r'\s*\(.*?\)', '', name)
        return name.replace(' ', '') + suffix
    return model_id or '?'


def get_git_info(cwd: str) -> tuple[str, str]:
    """Return (branch, status_indicator)."""
    if not cwd or not os.path.isdir(cwd):
        return '', ''
    try:
        branch = subprocess.run(
            ['git', '-C', cwd, 'branch', '--show-current'],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
        if not branch:
            return '', ''

        changes = subprocess.run(
            ['git', '-C', cwd, '--no-optional-locks', 'status', '--porcelain'],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()

        change_count = len(changes.splitlines()) if changes else 0
        if change_count > 0:
            return branch, f'{C_DIRTY}{change_count}{RST}'
        return branch, f'{C_OK}✓{RST}'
    except Exception:
        return '', ''


def get_context_info(data: dict) -> tuple[int, int, int]:
    """Extract context info from Claude Code JSON.
    Returns: (tokens_in_context, context_size, used_percentage)
    """
    cw = data.get('context_window') or {}
    ctx_size = cw.get('context_window_size') or 200000

    # Current context = last request's input (incl. cache) tokens
    cu = cw.get('current_usage') or {}
    tokens = sum(int(cu.get(k) or 0) for k in (
        'input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))

    used_pct = cw.get('used_percentage')
    if used_pct is None:
        remaining = cw.get('remaining_percentage')
        if tokens:
            used_pct = tokens * 100 / ctx_size
        elif remaining is not None:
            used_pct = 100 - remaining
        else:
            used_pct = 0
    used_pct = max(0, min(100, int(round(float(used_pct)))))

    if not tokens:
        tokens = ctx_size * used_pct // 100
    return tokens, ctx_size, used_pct


def fmt_tokens(n: int) -> str:
    """Format token count: 850, 49k, 1.0M."""
    if n >= 1_000_000:
        return f'{n / 1_000_000:.1f}M'.replace('.0M', 'M')
    if n >= 1000:
        return f'{n // 1000}k'
    return str(n)


def fmt_duration(ms) -> str:
    """Format milliseconds as 45s / 12m / 1h05m."""
    try:
        sec = int(ms) // 1000
    except (TypeError, ValueError):
        return ''
    if sec < 60:
        return f'{sec}s'
    if sec < 3600:
        return f'{sec // 60}m'
    return f'{sec // 3600}h{(sec % 3600) // 60:02d}m'


def bar(val: int, max_val: int, length: int, color: str) -> str:
    """Build a progress bar."""
    if max_val <= 0:
        return f'{C_BAR_E}{"░" * length}{RST}'
    filled = min(val * length // max_val, length)
    if val > 0 and filled == 0:
        filled = 1
    return ''.join(
        f'{color}▓{RST}' if i < filled else f'{C_BAR_E}░{RST}'
        for i in range(length)
    )


def time_until(iso_time: str) -> str:
    """Calculate time remaining until reset."""
    if not iso_time:
        return '?'
    try:
        if isinstance(iso_time, (int, float)) or str(iso_time).isdigit():
            reset_time = datetime.fromtimestamp(float(iso_time), timezone.utc)
        else:
            # Parse ISO format: 2024-01-15T10:30:00.000Z
            reset_time = datetime.fromisoformat(str(iso_time).replace('Z', '+00:00'))
        now = datetime.now(timezone.utc)
        diff = (reset_time - now).total_seconds()

        if diff <= 0:
            return '0:00'
        if diff < 86400:
            hours = int(diff // 3600)
            mins = int((diff % 3600) // 60)
            return f'{hours}:{mins:02d}'
        return f'{int(diff // 86400)}d'
    except Exception:
        return '?'


def lim_color(pct: str) -> str:
    """Get color based on percentage."""
    if pct == '?':
        return DIM
    try:
        val = int(pct)
        if val < 50:
            return C_OK
        if val < 80:
            return C_WARN
        return C_HIGH
    except ValueError:
        return DIM


def get_usage_cache() -> tuple[str, str, str, str]:
    """Read usage limits from cache file."""
    cache_path = Path.home() / '.claude' / 'usage_cache'
    script_path = Path.home() / '.claude' / 'scripts' / 'update-usage-cache.py'

    h5, d7, h5_r, d7_r = '?', '?', '', ''

    if cache_path.exists():
        try:
            age = datetime.now().timestamp() - cache_path.stat().st_mtime
            parts = cache_path.read_text().strip().split()
            if len(parts) >= 2:
                h5 = parts[0] or '?'
                d7 = parts[1] or '?'
            if len(parts) >= 4:
                h5_r = parts[2] or ''
                d7_r = parts[3] or ''

            # Refresh cache in background if older than 120 seconds (2 min) to avoid API 429
            if age > 120 and script_path.exists():
                subprocess.Popen(
                    [sys.executable, str(script_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW
                )
        except Exception:
            pass
    elif script_path.exists():
        # No cache, trigger update
        subprocess.Popen(
            [sys.executable, str(script_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW
        )

    return h5, d7, h5_r, d7_r


def get_rate_limits(data: dict) -> tuple[str, str, str, str]:
    """Prefer rate limits supplied by Claude Code; fall back to the API cache."""
    rl = data.get('rate_limits') or {}
    h5 = rl.get('five_hour') or {}
    d7 = rl.get('seven_day') or {}
    if h5.get('used_percentage') is not None or d7.get('used_percentage') is not None:
        def pct(x):
            v = x.get('used_percentage')
            return '?' if v is None else str(int(round(float(v))))
        return pct(h5), pct(d7), h5.get('resets_at') or '', d7.get('resets_at') or ''
    return get_usage_cache()


def main():
    # Read input JSON from stdin
    try:
        data = json.loads(sys.stdin.buffer.read().decode('utf-8', errors='replace'))
    except json.JSONDecodeError:
        print('?')
        return

    model = get_short_model(data.get('model') or {})
    workspace = data.get('workspace') or {}
    cwd = workspace.get('current_dir') or data.get('cwd', '')
    dir_name = os.path.basename(os.path.normpath(cwd)) if cwd else '?'
    branch, git_st = get_git_info(cwd)

    tokens, ctx_size, used_pct = get_context_info(data)
    ctx_color = C_BAR
    if used_pct >= 90:
        ctx_color = C_HIGH
    elif used_pct >= 70:
        ctx_color = C_WARN

    h5, d7, h5_r, d7_r = get_rate_limits(data)

    sep = f' {C_SEP}│{RST} '

    # ── Line 1: model │ dir (branch) │ context ──
    out = f'{C_MODEL}{BLD}{model}{RST}'
    out += f'{sep}{C_DIR}{dir_name}{RST}'
    if branch:
        out += f' {DIM}({RST}{C_BRANCH}{branch}{RST}{DIM}){RST} {git_st}'
    out += (f'{sep}{DIM}Ctx{RST} {bar(used_pct, 100, 10, ctx_color)} '
            f'{ctx_color}{used_pct}%{RST} {DIM}{fmt_tokens(tokens)}/{fmt_tokens(ctx_size)}{RST}')

    # ── Line 2: 5h │ 7d │ cost · duration · lines changed ──
    c5, c7 = lim_color(h5), lim_color(d7)
    h5_val = int(h5) if h5.isdigit() else 0
    d7_val = int(d7) if d7.isdigit() else 0
    line2 = f'{DIM}5h{RST} {bar(h5_val, 100, 8, c5)} {c5}{h5}%{RST} {DIM}({time_until(h5_r)}){RST}'
    line2 += f'{sep}{DIM}7d{RST} {bar(d7_val, 100, 8, c7)} {c7}{d7}%{RST} {DIM}({time_until(d7_r)}){RST}'

    cost = data.get('cost') or {}
    extras = []
    usd = cost.get('total_cost_usd')
    if usd is not None:
        extras.append(f'{C_WARN}${float(usd):.2f}{RST}')
    dur = fmt_duration(cost.get('total_duration_ms'))
    if dur:
        extras.append(f'{C_TXT}⏱ {dur}{RST}')
    added = cost.get('total_lines_added') or 0
    removed = cost.get('total_lines_removed') or 0
    if added or removed:
        extras.append(f'{C_OK}+{added}{RST}{DIM}/{RST}{C_HIGH}-{removed}{RST}')
    if extras:
        line2 += sep + f' {DIM}·{RST} '.join(extras)

    print(out)
    print(line2)


if __name__ == '__main__':
    main()
