"""FastMCP server exposing read-only Veeam Backup & Replication tools.

Configuration is taken entirely from environment variables (no secrets in
code or config files):

    VEEAM_HOST          Backup server hostname/IP or full base URL
    VEEAM_PORT          REST port (9419 typical for VBR 12.x/13.0, 443 on
                       13.1+; ignored if VEEAM_HOST is a URL)
    VEEAM_USER          Veeam-local account username
    VEEAM_PASSWORD      Veeam-local account password
    VEEAM_VERIFY_TLS    "true" (default) / "false" for self-signed certificates

A local .env file is loaded automatically when present.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:  # optional convenience: load .env from the project root if present
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # pragma: no cover
    pass

from fastmcp import FastMCP

from .client import VeeamAPIError, VeeamAuthError, VeeamClient, build_base_url

mcp = FastMCP("veeam")


def _client() -> VeeamClient:
    host = os.environ.get("VEEAM_HOST", "").strip()
    user = os.environ.get("VEEAM_USER", "").strip()
    password = os.environ.get("VEEAM_PASSWORD", "")

    missing = [
        name
        for name, value in (
            ("VEEAM_HOST", host),
            ("VEEAM_USER", user),
            ("VEEAM_PASSWORD", password),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            "Missing configuration: " + ", ".join(missing)
            + ". Set them as environment variables or in a .env file "
            "(see .env.example)."
        )

    port_raw = os.environ.get("VEEAM_PORT", "").strip()
    port = int(port_raw) if port_raw else None
    verify = os.environ.get("VEEAM_VERIFY_TLS", "true").strip().lower() not in (
        "false",
        "0",
        "no",
    )

    return VeeamClient(
        base_url=build_base_url(host, port),
        username=user,
        password=password,
        verify_tls=verify,
    )


# ------------------------------------------------------------------- tools


@mcp.tool
def veeam_connection_test() -> dict:
    """Test connectivity and authentication against the Veeam Backup & Replication
    server. Returns the authenticated identity context or a readable error."""
    try:
        client = _client()
        client._authenticate()  # noqa: SLF001 - deliberate connectivity probe
        return {"status": "ok", "server": client.base_url, "api_version": client.api_version}
    except (VeeamAuthError, VeeamAPIError, RuntimeError, ValueError) as exc:
        return {"status": "error", "message": str(exc)}


@mcp.tool
def veeam_job_states(
    name_filter: str | None = None,
    last_result_filter: str | None = None,
    status_filter: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """List backup/replication job states from the Veeam server.

    Args:
        name_filter: Wildcard pattern for job names (e.g. "*SQL*", "*Weekly*").
        last_result_filter: One of Success, Warning, Failed, None.
        status_filter: One of Running, Stopped, Disabled, Enabled, Stopping, Stopped, Starting.
        limit: Maximum number of jobs to return (default 50).
    """
    params: dict[str, Any] = {"limit": limit}
    if name_filter:
        params["nameFilter"] = name_filter
    if last_result_filter:
        params["lastResultFilter"] = last_result_filter
    if status_filter:
        params["statusFilter"] = status_filter

    data = _client().get("/api/v1/jobs/states", params=params)
    jobs = data.get("data", []) if isinstance(data, dict) else data
    return [
        {
            "name": job.get("name"),
            "type": job.get("type"),
            "status": job.get("status"),
            "lastResult": job.get("lastResult"),
            "lastRun": job.get("lastRun"),
            "nextRun": job.get("nextRun"),
            "progressPercent": job.get("progressPercent"),
            "repository": job.get("repositoryName"),
        }
        for job in jobs
    ]


@mcp.tool
def veeam_task_sessions(
    result_filter: str | None = None,
    type_filter: str | None = None,
    created_after: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """List task sessions (backup jobs, restores, replication, SureBackup, AV scans, ...)
    with their state and result.

    Args:
        result_filter: One of Success, Warning, Failed, None.
        type_filter: One of Backup, Restore, Antivirus, Replica.
        created_after: Only sessions created at/after this ISO timestamp, e.g. "2026-01-01T00:00:00".
        limit: Maximum number of sessions to return (default 50).
    """
    params: dict[str, Any] = {"limit": limit, "orderColumn": "CreationTime", "orderAsc": False}
    if result_filter:
        params["resultFilter"] = result_filter
    if type_filter:
        params["typeFilter"] = type_filter
    if created_after:
        params["createdAfterFilter"] = created_after

    data = _client().get("/api/v1/taskSessions", params=params)
    sessions = data.get("data", []) if isinstance(data, dict) else data
    return [
        {
            "name": session.get("name"),
            "type": session.get("type"),
            "sessionType": session.get("sessionType"),
            "state": session.get("state"),
            "result": session.get("result"),
            "creationTime": session.get("creationTime"),
            "endTime": session.get("endTime"),
            "initiatedBy": session.get("initiatedBy"),
        }
        for session in sessions
    ]


@mcp.tool
def veeam_automation_sessions(
    result_filter: str | None = None,
    created_after: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """List infrastructure/automation sessions (configuration backup, repository
    maintenance, failover, instant recovery, agent operations, ...).

    Args:
        result_filter: One of Success, Warning, Failed, None.
        created_after: Only sessions created at/after this ISO timestamp, e.g. "2026-01-01T00:00:00".
        limit: Maximum number of sessions to return (default 50).
    """
    params: dict[str, Any] = {"limit": limit, "orderColumn": "CreationTime", "orderAsc": False}
    if result_filter:
        params["resultFilter"] = result_filter
    if created_after:
        params["createdAfterFilter"] = created_after

    data = _client().get("/api/v1/automation/sessions", params=params)
    sessions = data.get("data", []) if isinstance(data, dict) else data
    return [
        {
            "name": session.get("name"),
            "sessionType": session.get("sessionType"),
            "state": session.get("state"),
            "result": session.get("result"),
            "creationTime": session.get("creationTime"),
            "endTime": session.get("endTime"),
            "initiatedBy": session.get("initiatedBy"),
        }
        for session in sessions
    ]


@mcp.tool
def veeam_repositories(limit: int = 50) -> list[dict]:
    """List backup repositories with capacity and state (free space, media pools)."""
    data = _client().get("/api/v1/backupInfrastructure/repositories/states", params={"limit": limit})
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_backups(name_filter: str | None = None, limit: int = 50) -> list[dict]:
    """List stored backups (per job: size, state, repository)."""
    params: dict[str, Any] = {"limit": limit}
    if name_filter:
        params["nameFilter"] = name_filter
    data = _client().get("/api/v1/backups", params=params)
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_restore_points(backup_id: str | None = None, limit: int = 50) -> list[dict]:
    """List available restore points, optionally filtered to one backup."""
    params: dict[str, Any] = {"limit": limit}
    if backup_id:
        params["backupId"] = backup_id
    data = _client().get("/api/v1/restorePoints", params=params)
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_session_details(session_id: str) -> dict:
    """Return full details of one session (backup/restore/automation) by its ID."""
    return _client().get(f"/api/v1/sessions/{session_id}")


@mcp.tool
def veeam_session_logs(session_id: str, limit: int = 200) -> list:
    """Return log lines for a task session — the primary source for WHY a job failed.

    Args:
        session_id: Task session ID (from veeam_task_sessions).
        limit: Maximum number of log lines (default 200).
    """
    data = _client().get(f"/api/v1/taskSessions/{session_id}/logs", params={"limit": limit})
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_managed_servers(limit: int = 50) -> list[dict]:
    """List managed infrastructure servers (vCenter, Hyper-V hosts, agents) and state."""
    data = _client().get("/api/v1/backupInfrastructure/managedServers", params={"limit": limit})
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_proxies(limit: int = 50) -> list[dict]:
    """List backup proxies and their states/roles."""
    data = _client().get("/api/v1/backupInfrastructure/proxies/states", params={"limit": limit})
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_malware_events(limit: int = 50) -> list[dict]:
    """List malware/ransomware detection events from backup scans."""
    data = _client().get("/api/v1/malwareDetection/events", params={"limit": limit})
    return data.get("data", []) if isinstance(data, dict) else data


@mcp.tool
def veeam_license() -> dict:
    """Return Veeam license info and instance/capacity usage."""
    client = _client()
    return {"license": client.get("/api/v1/license"), "capacity": client.get("/api/v1/license/capacity")}


def main() -> None:
    """Console entry point: run the server over stdio (default) or streamable HTTP.

    Set MCP_TRANSPORT=http to serve Streamable HTTP instead of stdio; the
    endpoint is then at http://MCP_HOST:MCP_PORT + MCP_PATH (default /mcp).
    """
    transport = os.environ.get("MCP_TRANSPORT", "stdio").strip().lower()
    if transport in ("http", "streamable-http"):
        mcp.run(
            transport="http",
            host=os.environ.get("MCP_HOST", "127.0.0.1"),
            port=int(os.environ.get("MCP_PORT", "8801")),
            path=os.environ.get("MCP_PATH", "/mcp"),
        )
    else:
        mcp.run()


if __name__ == "__main__":
    main()