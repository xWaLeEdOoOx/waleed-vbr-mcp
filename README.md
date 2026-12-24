# waleed-vbr-mcp

**Language:** English | [العربية](README-AR.md)

A lean **Model Context Protocol (MCP)** server that gives AI assistants
read-only access to a **Veeam Backup & Replication** server through its native
REST API. No Veeam SDK, no containers required, no secrets in code.

## Why

Community "Veeam MCP" servers come and go. This one is ~200 lines of
dependency-light Python talking directly to the documented VBR REST API
(`https://<server>:9419/api/v1/...`, Bearer auth via `/api/oauth2/token`),
so you own the whole surface and can audit every line before it touches
your backup infrastructure.

Companion project: [waleed-vone-mcp](https://github.com/xWaLeEdOoOx/waleed-vone-mcp)
(covers Veeam ONE monitoring and reporting data).

## Tools

| Tool | Backing endpoint | Purpose |
|---|---|---|
| `veeam_connection_test` | `/api/oauth2/token` | Verify connectivity + credentials |
| `veeam_job_states` | `/api/v1/jobs/states` | Job status, last result, progress, next run |
| `veeam_task_sessions` | `/api/v1/taskSessions` | Backup/restore/replica/AV session history |
| `veeam_automation_sessions` | `/api/v1/automation/sessions` | Infrastructure & automation sessions |
| `veeam_repositories` | `/backupInfrastructure/repositories/states` | Repository capacity and state |
| `veeam_backups` | `/backups` | Stored backups per job (size, state) |
| `veeam_restore_points` | `/restorePoints` | Available restore points |
| `veeam_session_details` | `/sessions/{id}` | Full details of one session |
| `veeam_session_logs` | `/taskSessions/{id}/logs` | Job log lines — why a job failed |
| `veeam_managed_servers` | `/backupInfrastructure/managedServers` | vCenter/Hyper-V hosts and agents |
| `veeam_proxies` | `/backupInfrastructure/proxies/states` | Proxy states and roles |
| `veeam_malware_events` | `/malwareDetection/events` | Ransomware/malware scan hits |
| `veeam_license` | `/license` + `/license/capacity` | License and capacity usage |

All tools are **read-only** by design. Start with a Veeam role as limited as
`Veeam Backup Viewer`.

## Setup

```bash
git clone https://github.com/<you>/waleed-vbr-mcp.git
cd waleed-vbr-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env   # then edit: host, user, password
```

Prerequisites on the Veeam side:

1. REST API service enabled on the backup server (port 9419 by default; 443 on VBR 13.1+).
2. A Veeam-local account with a read-only role (custom roles are **not** allowed
   for token auth — use a built-in role such as *Veeam Backup Viewer*).
3. Firewall allowing the MCP host to reach TCP 9419.
4. If the server uses its default self-signed certificate, set
   `VEEAM_VERIFY_TLS=false` (or better, install a trusted certificate).

## MCP client configuration (stdio)

Any MCP client works. Example for Claude Desktop / MetaMCP-style stdio registration:

```json
{
  "mcpServers": {
    "veeam": {
      "command": "/path/to/waleed-vbr-mcp/.venv/bin/veeam-mcp",
      "env": {
        "VEEAM_HOST": "backup01.example.com",
        "VEEAM_PORT": "9419",
        "VEEAM_USER": "veeam-ro",
        "VEEAM_PASSWORD": "***",
        "VEEAM_VERIFY_TLS": "true"
      }
    }
  }
}
```

Or run it directly: `python -m veeam_mcp.server`.

### Streamable HTTP transport

Instead of stdio, the server can serve Streamable HTTP at `http://HOST:PORT/mcp`:

```bash
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=8801 .venv/bin/veeam-mcp
```

The HTTP endpoint has **no authentication** — keep it bound to loopback or put
it behind an authenticating reverse proxy. Default port 8801 (8802 in the
companion VONE project) so both can run side by side.

For MetaMCP: register this stdio command as an upstream server, then expose
MetaMCP's aggregated endpoint to your clients as usual.

## Security notes

- Credentials come **only** from environment variables / `.env` (gitignored).
- Tokens are held in memory only, refreshed on expiry, never logged.
- The server performs GET requests only — it cannot start, stop, or restore jobs.

## License

MIT
