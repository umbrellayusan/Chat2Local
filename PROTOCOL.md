# Chat2Local Bridge Protocol (v1)

Chat2Local connects any browser-based AI chat window to a strictly sandboxed local workspace using a transparent, auditable JSON protocol.

## 1. Command Block (AI -> Local Server)

The model outputs a fenced code block starting with either `###CHAT2LOCAL_V1###` or legacy `###GEMINI_BRIDGE_V1###`:

```text
###CHAT2LOCAL_V1###
{
  "ops": [
    { "action": "list_dir", "path": ".", "max_depth": 3 },
    { "action": "read_file", "path": "src/app.py", "start_line": 1, "end_line": 120 }
  ]
}
```

## 2. Supported Operations

| Action | Fields | Safety Guard |
| :--- | :--- | :--- |
| `list_dir` | `path`, `max_depth` | Workspace-locked; skips `node_modules`, `.git`, build folders |
| `grep_search` | `path`, `query`, `case_sensitive`, `max_results` | Pure-stdlib workspace search; skips ignored dirs & secret patterns |
| `read_file` | `path`, `start_line`, `end_line` | Blocks `.env`, `.pem`, `.key`, private key & mnemonic patterns |
| `write_file` | `path`, `content` | Auto-backup to `.bridge_backup/` before overwrite; confirmation unless `--yolo` |
| `replace_text` | `path`, `old_text`, `new_text`, `first_only` | Exact match check + auto-backup before edit |
| `run_cmd` | `command`, `timeout`, `detach` | Runs inside workspace root; `detach: true` starts daemons without blocking; timeout/abort kills full process tree |
| `git_snapshot` | `message` | Optional pre-edit safety checkpoint commit or status summary |

## 3. Result Block (Local Server -> AI)

```text
###BRIDGE_RESULT###
```json
[
  { "action": "list_dir", "ok": true, "count": 12, "files": ["README.md"] }
]
```
```

## 4. Security Boundaries

- Local HTTP server binds strictly to `127.0.0.1` (never exposed to LAN/WAN).
- Every request requires `X-Bridge-Token` matched via constant-time comparison.
- Path traversal (`../`) and sensitive secret files are rejected before disk I/O.
- Automatic loop circuit-breaker pauses after 15 consecutive turns to prevent runaway loops or platform rate limits.
