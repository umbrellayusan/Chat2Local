"""Local File-Sink MCP Task Queue & Deterministic Sandbox for Chat2Local v1.2.0.

Zero third-party dependencies (pure Python 3.10+ standard library) so every
developer can audit every line of path locking, sensitive-file blocking,
backup creation, and entitlement gating.
"""

from __future__ import annotations

import datetime
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import threading
import time

PORTAL_PRO_URL = "https://crypto-winter.xyz/portal/#chat2local-pro"
MCP_TRIAL_MAX_RUNS = 5
MCP_TRIAL_MAX_REFS = 2
MCP_PRO_MAX_REFS = 12
MCP_MAX_REF_BYTES = 120_000
MCP_MAX_TOTAL_REF_BYTES = 320_000
MCP_MAX_OUTPUT_BYTES = 4_000_000
WORKER_TTL_SECONDS = 20.0
VALID_PLATFORMS = ("auto", "gemini", "chatgpt", "claude", "deepseek")

SENSITIVE_PATTERNS = (
    ".env",
    ".pem",
    ".key",
    "keystore",
    "id_rsa",
    "id_ed25519",
    "mnemonic",
    "private_key",
    "seed_phrase",
    "recovery_phrase",
    ".p12",
    ".pfx",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".secret",
    "publish_tokens",
    ".bridge_token",
    ".bridge_state",
)
BLOCKED_DIR_PARTS = {".git", ".bridge_backup"}

_MARKDOWN_EXTS = {".md", ".markdown", ".mdx"}
_OPEN_FENCE_RE = re.compile(r"^(`{3,})([^\r\n]*)\r?\n")


def is_sensitive_target(root: Path, target: Path) -> bool:
    """Block sensitive filenames and protected directories anywhere inside rel path."""
    try:
        rel_parts = target.relative_to(root).parts
    except ValueError:
        return True
    for part in rel_parts:
        low = part.lower()
        if low in BLOCKED_DIR_PARTS:
            return True
        if any(pat in low for pat in SENSITIVE_PATTERNS):
            return True
    return False


def normalize_allowlist(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        items = [x.strip() for x in re.split(r"[,;\n]+", raw) if x.strip()]
    elif isinstance(raw, (list, tuple)):
        items = [str(x).strip() for x in raw if str(x).strip()]
    else:
        return []
    cleaned: list[str] = []
    for item in items:
        norm = item.replace("\\", "/").strip("/")
        if norm and norm != "." and norm not in cleaned:
            cleaned.append(norm)
    return cleaned


def safe_workspace_path(
    root: Path,
    rel_path: str,
    *,
    for_write: bool = False,
    write_allowlist: list[str] | None = None,
) -> tuple[Path, str]:
    """Resolve rel_path strictly inside workspace root with sensitive & allowlist checks."""
    raw = str(rel_path or "").strip()
    if not raw:
        raise ValueError("路径不能为空")
    if "\x00" in raw:
        raise PermissionError("路径包含非法空字节")
    root_resolved = root.resolve()
    candidate = Path(raw)
    if candidate.is_absolute():
        target = candidate.resolve()
    else:
        target = (root_resolved / candidate).resolve()
    try:
        common = os.path.commonpath([str(root_resolved), str(target)])
    except ValueError as exc:
        raise PermissionError(f"路径越界被拦截: {raw}") from exc
    if common != str(root_resolved):
        raise PermissionError(f"路径越界被拦截: {raw}")
    if target == root_resolved:
        raise PermissionError("禁止直接操作工作区根目录本身")
    if is_sensitive_target(root_resolved, target):
        raise PermissionError(f"命中敏感文件/保护目录规则被拦截: {raw}")

    rel_posix = target.relative_to(root_resolved).as_posix()
    allow = normalize_allowlist(write_allowlist)
    if for_write and allow:
        allowed_match = False
        for prefix in allow:
            allowed_dir = (root_resolved / prefix).resolve()
            try:
                if os.path.commonpath([str(root_resolved), str(allowed_dir)]) != str(root_resolved):
                    continue
                if os.path.commonpath([str(allowed_dir), str(target)]) == str(allowed_dir):
                    allowed_match = True
                    break
            except ValueError:
                continue
        if not allowed_match:
            raise PermissionError(
                f"写入路径不在允许目录白名单内: {rel_posix}（当前允许: {', '.join(allow)}）"
            )
    return target, rel_posix


def backup_existing_file(root: Path, target: Path) -> str | None:
    if not target.exists() or not target.is_file():
        return None
    root_resolved = root.resolve()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    rel = target.relative_to(root_resolved)
    bak_path = root_resolved / ".bridge_backup" / ts / rel
    bak_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, bak_path)
    return bak_path.relative_to(root_resolved).as_posix()


def strip_outer_code_fence(raw_text: str, output_path: str = "") -> str:
    """Deterministically strip an outer Markdown code fence returned by Web AI."""
    text = (raw_text or "").replace("\r\n", "\n").strip()
    if not text:
        return ""
    ext = Path(output_path).suffix.lower() if output_path else ""
    is_markdown = ext in _MARKDOWN_EXTS

    # Case 1: entire response is wrapped in one outer fenced block (``` or ````)
    m = _OPEN_FENCE_RE.match(text)
    if m:
        fence = m.group(1)
        lang = m.group(2).strip().lower()
        body = text[m.end():]
        close_re = re.compile(rf"\n{re.escape(fence)}\s*$")
        cm = close_re.search(body)
        if cm:
            inner = body[: cm.start()]
            # Guard against multiple sequential blocks (e.g. ```a``` ... ```b```)
            inner_closes = re.findall(rf"(?m)^{re.escape(fence)}\s*$", inner)
            if not inner_closes and (not is_markdown or lang in ("", "md", "markdown")):
                return inner.rstrip() + "\n"

    # Case 2: non-markdown output with brief chat preamble/postscript around one dominant code block
    if not is_markdown:
        blocks = list(re.finditer(r"(?ms)^(`{3,})[^\n]*\n(.*?)\n\1[ \t]*$", text))
        if len(blocks) == 1:
            blk = blocks[0]
            outside_len = blk.start() + (len(text) - blk.end())
            if outside_len <= 300 and len(blk.group(2)) >= 20:
                return blk.group(2).rstrip() + "\n"

    return text + "\n"


def assemble_delegation_prompt(
    root: Path,
    instruction: str,
    output_path: str,
    ref_paths: list[str],
) -> tuple[str, list[dict]]:
    """Read reference files locally inside sandbox and build compact web-AI prompt."""
    refs_meta: list[dict] = []
    sections: list[str] = []
    total_bytes = 0
    for rp in ref_paths:
        target, rel_posix = safe_workspace_path(root, rp, for_write=False)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"参考文件不存在: {rp}")
        raw = target.read_bytes()
        truncated = False
        if len(raw) > MCP_MAX_REF_BYTES:
            raw = raw[:MCP_MAX_REF_BYTES]
            truncated = True
        if total_bytes + len(raw) > MCP_MAX_TOTAL_REF_BYTES:
            remain = max(0, MCP_MAX_TOTAL_REF_BYTES - total_bytes)
            raw = raw[:remain]
            truncated = True
        total_bytes += len(raw)
        content = raw.decode("utf-8", errors="replace")
        refs_meta.append({"path": rel_posix, "bytes": len(raw), "truncated": truncated})
        note = " [truncated]" if truncated else ""
        sections.append(f"### Reference File: {rel_posix}{note}\n````\n{content}\n````")

    header = [
        "[Chat2Local Reverse MCP Task]",
        f"Target output file: `{output_path}`",
        "Rules:",
        "1. Output ONLY the complete final content for the target file.",
        "2. You may wrap the entire file inside ONE single outer fenced code block, or output raw text directly.",
        "3. Do NOT include conversational explanations before or after the file content.",
        "4. Do NOT emit `###CHAT2LOCAL_V1###` JSON commands; the local sandbox will save your reply directly.",
        "",
        "### Task Instruction",
        instruction.strip(),
    ]
    if sections:
        header.append("")
        header.extend(sections)
    return "\n".join(header), refs_meta


def build_ide_mcp_config(home_dir: Path, script_dir: Path | None = None) -> dict:
    """Build universal mcpServers JSON compatible with Antigravity, Cursor, and Claude Code."""
    bin_script = (home_dir.expanduser().resolve() / "bin" / "mcp_stdio.py")
    if not bin_script.exists() and script_dir is not None:
        candidate = script_dir.resolve() / "mcp_stdio.py"
        if candidate.exists():
            bin_script = candidate
    py_exe = str(Path(getattr(sys, "_base_executable", None) or sys.executable).resolve())
    return {
        "mcpServers": {
            "chat2local": {
                "command": py_exe,
                "args": [str(bin_script)],
            }
        }
    }


class McpTaskQueue:
    """Thread-safe local reverse-MCP task queue with File-Sink direct disk writing."""

    def __init__(self, state, home_dir: Path, port: int, base_dir: Path):
        self.state = state
        self.home_dir = home_dir.expanduser().resolve()
        self.port = int(port)
        self.base_dir = base_dir.resolve()
        self._cond = threading.Condition(threading.Lock())
        self._tasks: dict[str, dict] = {}
        self._queue: list[str] = []
        self._workers: dict[str, dict] = {}
        self._recent_writes: list[dict] = []

    def _prune_workers_locked(self, now: float) -> None:
        stale = [wid for wid, w in self._workers.items() if now - w["last_seen"] > WORKER_TTL_SECONDS]
        for wid in stale:
            self._workers.pop(wid, None)

    def _active_workers_locked(self, now: float) -> list[dict]:
        self._prune_workers_locked(now)
        out = []
        for wid, w in self._workers.items():
            out.append({
                "worker_id": wid,
                "platform": w["platform"],
                "label": w["label"],
                "busy_task_id": w.get("busy_task_id"),
                "age_sec": round(max(0.0, now - w["last_seen"]), 1),
            })
        return out

    def register_heartbeat(
        self,
        worker_id: str,
        platform: str,
        label: str = "",
        busy_task_id: str | None = None,
    ) -> dict:
        wid = str(worker_id or "").strip()[:64] or secrets.token_hex(6)
        plat = str(platform or "gemini").strip().lower()
        if plat not in VALID_PLATFORMS or plat == "auto":
            plat = "gemini"
        now = time.monotonic()
        with self._cond:
            self._workers[wid] = {
                "platform": plat,
                "label": str(label or plat.title())[:32],
                "last_seen": now,
                "busy_task_id": busy_task_id or None,
            }
            workers = self._active_workers_locked(now)
            queued = sum(1 for tid in self._queue if self._tasks.get(tid, {}).get("status") == "queued")
            running = sum(1 for t in self._tasks.values() if t.get("status") == "running")
        return {
            "ok": True,
            "worker_id": wid,
            "queued": queued,
            "running": running,
            "workers": workers,
            "license": self.state.mcp_entitlement_summary(),
        }

    def status_snapshot(self) -> dict:
        now = time.monotonic()
        with self._cond:
            workers = self._active_workers_locked(now)
            queued = sum(1 for tid in self._queue if self._tasks.get(tid, {}).get("status") == "queued")
            running_tasks = [
                {
                    "task_id": t["task_id"],
                    "output_path": t["output_path"],
                    "platform": t["claimed_platform"] or t["platform"],
                    "attempt": t["attempt"],
                    "elapsed_sec": round(now - t["created_mono"], 1),
                }
                for t in self._tasks.values()
                if t.get("status") == "running"
            ]
            recent = list(self._recent_writes[:10])
        return {
            "ok": True,
            "root": str(self.state.root),
            "port": self.port,
            "write_allowlist": self.state.get_write_allowlist(),
            "workers": workers,
            "online_platforms": sorted({w["platform"] for w in workers}),
            "queued": queued,
            "running": len(running_tasks),
            "running_tasks": running_tasks,
            "recent_writes": recent,
            "license": self.state.mcp_entitlement_summary(),
            "ide_config": build_ide_mcp_config(self.home_dir, self.base_dir),
        }

    def submit_task(
        self,
        *,
        instruction: str,
        output_path: str,
        ref_paths: list[str] | None = None,
        platform: str = "auto",
        overwrite: bool = True,
    ) -> tuple[bool, int, dict]:
        inst = str(instruction or "").strip()
        if not inst:
            return False, 400, {"ok": False, "error": "instruction 不能为空"}
        plat = str(platform or "auto").strip().lower()
        if plat not in VALID_PLATFORMS:
            return False, 400, {"ok": False, "error": f"不支持的 platform: {plat}（可选: {', '.join(VALID_PLATFORMS)}）"}
        refs = [str(x).strip() for x in (ref_paths or []) if str(x).strip()]

        # 1. Entitlement check (strict Free / Trial / Pro gate before touching disk)
        allowed, reason, ent = self.state.check_mcp_entitlement(plat, len(refs), consume_trial=False)
        if not allowed:
            return False, 402, {"ok": False, "code": "PRO_REQUIRED", "error": reason, "license": ent}

        # 2. Validate output_path & overwrite policy strictly inside sandbox
        allowlist = self.state.get_write_allowlist()
        try:
            target, rel_out = safe_workspace_path(
                self.state.root, output_path, for_write=True, write_allowlist=allowlist
            )
        except (PermissionError, ValueError) as exc:
            return False, 403, {"ok": False, "code": "SANDBOX_BLOCKED", "error": str(exc)}
        if target.exists() and not overwrite:
            return False, 409, {"ok": False, "error": f"目标文件已存在且 overwrite=false: {rel_out}"}

        # 3. Input-side File-Sink: read ref_paths locally inside sandbox & assemble web prompt
        try:
            assembled_prompt, refs_meta = assemble_delegation_prompt(self.state.root, inst, rel_out, refs)
        except PermissionError as exc:
            return False, 403, {"ok": False, "code": "SANDBOX_BLOCKED", "error": str(exc)}
        except (FileNotFoundError, ValueError) as exc:
            return False, 400, {"ok": False, "error": str(exc)}

        # 4. Reserve trial slot atomically (refunded if task fails/cancels before write)
        allowed2, reason2, ent2 = self.state.check_mcp_entitlement(plat, len(refs), consume_trial=True)
        if not allowed2:
            return False, 402, {"ok": False, "code": "PRO_REQUIRED", "error": reason2, "license": ent2}
        trial_reserved = ent2.get("tier") == "trial"
        max_retries = 1 if ent2.get("tier") == "pro" else 0
        effective_platform = "gemini" if ent2.get("tier") == "trial" else plat

        task_id = f"mcp-{secrets.token_hex(6)}"
        now = time.monotonic()
        task = {
            "task_id": task_id,
            "status": "queued",
            "output_path": rel_out,
            "overwrite": bool(overwrite),
            "platform": effective_platform,
            "claimed_platform": None,
            "claimed_by": None,
            "prompt": assembled_prompt,
            "refs_meta": refs_meta,
            "created_mono": now,
            "updated_mono": now,
            "attempt": 1,
            "max_retries": max_retries,
            "trial_reserved": trial_reserved,
            "receipt": None,
            "error": "",
        }
        with self._cond:
            self._tasks[task_id] = task
            self._queue.append(task_id)
            workers = self._active_workers_locked(now)
            if len(self._tasks) > 80:
                done_ids = [
                    tid for tid, t in self._tasks.items()
                    if t["status"] in ("completed", "failed", "cancelled")
                ]
                for old_id in done_ids[: max(0, len(self._tasks) - 60)]:
                    self._tasks.pop(old_id, None)
            self._cond.notify_all()

        matching = [w for w in workers if effective_platform in ("auto", w["platform"])]
        hint = (
            ""
            if matching
            else "当前未检测到已开启 MCP Worker 的浏览器标签页；请在已登录的 AI 网页端打开 Chat2Local 面板并开启 MCP Worker。"
        )
        return True, 202, {
            "ok": True,
            "task_id": task_id,
            "status": "queued",
            "output_path": rel_out,
            "platform": effective_platform,
            "refs_loaded": len(refs_meta),
            "online_workers": len(matching),
            "hint": hint,
            "license": ent2,
        }

    def claim_next(self, worker_id: str, platform: str, label: str = "") -> dict:
        wid = str(worker_id or "").strip()[:64] or secrets.token_hex(6)
        plat = str(platform or "gemini").strip().lower()
        if plat not in VALID_PLATFORMS or plat == "auto":
            plat = "gemini"
        now = time.monotonic()
        with self._cond:
            self._workers[wid] = {
                "platform": plat,
                "label": str(label or plat.title())[:32],
                "last_seen": now,
                "busy_task_id": None,
            }
            for idx, tid in enumerate(list(self._queue)):
                task = self._tasks.get(tid)
                if not task or task["status"] != "queued":
                    if tid in self._queue:
                        self._queue.remove(tid)
                    continue
                if task["platform"] not in ("auto", plat):
                    continue
                self._queue.remove(tid)
                task["status"] = "running"
                task["claimed_by"] = wid
                task["claimed_platform"] = plat
                task["updated_mono"] = now
                self._workers[wid]["busy_task_id"] = tid
                self._cond.notify_all()
                return {
                    "ok": True,
                    "has_task": True,
                    "task": {
                        "task_id": tid,
                        "output_path": task["output_path"],
                        "platform": plat,
                        "attempt": task["attempt"],
                        "prompt": task["prompt"],
                    },
                }
        return {"ok": True, "has_task": False}

    def complete_task(self, task_id: str, worker_id: str, raw_content: str) -> tuple[bool, int, dict]:
        with self._cond:
            task = self._tasks.get(task_id)
            if not task:
                return False, 404, {"ok": False, "error": f"任务不存在: {task_id}"}
            if task["status"] == "cancelled":
                return False, 409, {"ok": False, "error": "任务已被取消，放弃写盘"}
            if task["status"] == "completed":
                return True, 200, {"ok": True, "receipt": task["receipt"]}
            rel_out = task["output_path"]
            overwrite = task["overwrite"]
            created_mono = task["created_mono"]
            claimed_platform = task["claimed_platform"] or task["platform"]
            attempt = task["attempt"]

        cleaned = strip_outer_code_fence(raw_content, rel_out)
        if not cleaned.strip():
            return self.fail_task(task_id, worker_id, "网页端返回内容为空")
        encoded = cleaned.encode("utf-8")
        if len(encoded) > MCP_MAX_OUTPUT_BYTES:
            return self.fail_task(task_id, worker_id, f"输出体积超过上限 ({len(encoded)} bytes)")

        allowlist = self.state.get_write_allowlist()
        try:
            target, verified_rel = safe_workspace_path(
                self.state.root, rel_out, for_write=True, write_allowlist=allowlist
            )
            if target.exists() and not overwrite:
                return self.fail_task(task_id, worker_id, f"目标文件已存在且 overwrite=false: {verified_rel}")
            backup_rel = backup_existing_file(self.state.root, target)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = target.with_name(f".{target.name}.{secrets.token_hex(4)}.c2l.tmp")
            tmp_path.write_bytes(encoded)
            os.replace(tmp_path, target)
        except Exception as exc:
            return self.fail_task(task_id, worker_id, f"本地沙箱写盘被拦截或失败: {exc}")

        lines = cleaned.splitlines()
        preview = lines[:6]
        elapsed = round(max(0.0, time.monotonic() - created_mono), 1)
        receipt = {
            "status": "completed",
            "task_id": task_id,
            "output_path": verified_rel,
            "bytes": len(encoded),
            "lines": len(lines),
            "preview_lines": preview,
            "backup_path": backup_rel,
            "platform": claimed_platform,
            "attempt": attempt,
            "elapsed_sec": elapsed,
        }
        write_entry = {
            "task_id": task_id,
            "output_path": verified_rel,
            "bytes": len(encoded),
            "lines": len(lines),
            "platform": claimed_platform,
            "backup_path": backup_rel,
            "at": datetime.datetime.now().strftime("%H:%M:%S"),
        }
        with self._cond:
            task["status"] = "completed"
            task["receipt"] = receipt
            task["prompt"] = ""  # Release memory once written
            task["updated_mono"] = time.monotonic()
            if worker_id in self._workers and self._workers[worker_id].get("busy_task_id") == task_id:
                self._workers[worker_id]["busy_task_id"] = None
            self._recent_writes.insert(0, write_entry)
            del self._recent_writes[20:]
            self._cond.notify_all()
        return True, 200, {"ok": True, "receipt": receipt}

    def fail_task(self, task_id: str, worker_id: str, error: str) -> tuple[bool, int, dict]:
        err_msg = str(error or "网页端生成失败").strip()[:500]
        refund_trial = False
        requeued = False
        with self._cond:
            task = self._tasks.get(task_id)
            if not task:
                return False, 404, {"ok": False, "error": f"任务不存在: {task_id}"}
            if worker_id in self._workers and self._workers[worker_id].get("busy_task_id") == task_id:
                self._workers[worker_id]["busy_task_id"] = None
            if task["status"] in ("completed", "cancelled"):
                return True, 200, {"ok": True, "status": task["status"]}
            if task["attempt"] <= task["max_retries"] and "拦截" not in err_msg:
                task["attempt"] += 1
                task["status"] = "queued"
                task["claimed_by"] = None
                task["error"] = err_msg
                task["updated_mono"] = time.monotonic()
                if task_id not in self._queue:
                    self._queue.append(task_id)
                requeued = True
            else:
                task["status"] = "failed"
                task["error"] = err_msg
                task["prompt"] = ""
                task["updated_mono"] = time.monotonic()
                if task.get("trial_reserved"):
                    task["trial_reserved"] = False
                    refund_trial = True
            self._cond.notify_all()
        if refund_trial:
            self.state.refund_mcp_trial()
        return True, 200, {"ok": True, "requeued": requeued, "status": "queued" if requeued else "failed", "error": err_msg}

    def cancel_task(self, task_id: str) -> tuple[bool, int, dict]:
        refund_trial = False
        with self._cond:
            task = self._tasks.get(task_id)
            if not task:
                return False, 404, {"ok": False, "error": f"任务不存在: {task_id}"}
            if task["status"] in ("completed", "failed", "cancelled"):
                return True, 200, {"ok": True, "task_id": task_id, "status": task["status"], "note": "任务已结束"}
            if task_id in self._queue:
                self._queue.remove(task_id)
            wid = task.get("claimed_by")
            if wid and wid in self._workers and self._workers[wid].get("busy_task_id") == task_id:
                self._workers[wid]["busy_task_id"] = None
            task["status"] = "cancelled"
            task["prompt"] = ""
            task["updated_mono"] = time.monotonic()
            if task.get("trial_reserved"):
                task["trial_reserved"] = False
                refund_trial = True
            self._cond.notify_all()
        if refund_trial:
            self.state.refund_mcp_trial()
        return True, 200, {"ok": True, "task_id": task_id, "status": "cancelled"}

    def wait_task(self, task_id: str, wait_seconds: float = 20.0) -> tuple[bool, int, dict]:
        capped = max(0.0, min(float(wait_seconds or 0.0), 25.0))
        deadline = time.monotonic() + capped
        with self._cond:
            task = self._tasks.get(task_id)
            if not task:
                return False, 404, {"ok": False, "error": f"任务不存在: {task_id}"}
            while task["status"] in ("queued", "running"):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._cond.wait(timeout=min(remaining, 1.0))
            status = task["status"]
            now = time.monotonic()
            if status == "completed":
                return True, 200, {"ok": True, **task["receipt"]}
            if status == "failed":
                return True, 200, {
                    "ok": False,
                    "status": "failed",
                    "task_id": task_id,
                    "output_path": task["output_path"],
                    "error": task["error"] or "网页端生成失败",
                }
            if status == "cancelled":
                return True, 200, {
                    "ok": False,
                    "status": "cancelled",
                    "task_id": task_id,
                    "output_path": task["output_path"],
                }
            workers = self._active_workers_locked(now)
            matching = [w for w in workers if task["platform"] in ("auto", w["platform"])]
            return True, 200, {
                "ok": True,
                "status": status,
                "task_id": task_id,
                "output_path": task["output_path"],
                "platform": task["claimed_platform"] or task["platform"],
                "attempt": task["attempt"],
                "elapsed_sec": round(now - task["created_mono"], 1),
                "online_workers": len(matching),
                "hint": "" if matching else "等待已开启 MCP Worker 的浏览器标签页领单",
            }
