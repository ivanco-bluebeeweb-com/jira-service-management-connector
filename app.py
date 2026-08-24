"""Jira Service Management Connector extension declaration.

JSM tickets are Jira issues living in service_desk-type projects. This connector
targets the Jira Service Desk API (customer-facing concepts: requests, SLA,
approvals, queues, organizations) plus the underlying Jira Platform API v3
(issue CRUD/transitions/comments/attachments/JQL search), Cloud only.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "jira-service-management-connector",
    version="0.1.0",
    display_name="Jira Service Management",
    description=(
        "Connect your own Jira Service Management (Cloud) site to manage customer "
        "requests, SLAs, approvals, queues, and organizations, plus the underlying "
        "Jira issues behind every service desk ticket."
    ),
    icon="icon.svg",
    capabilities=["jsm:read", "jsm:write"],
    actions_explicit=True,
    system=False,
)

chat = ChatExtension(
    ext,
    tool_name="jsm",
    description=(
        "Jira Service Management Connector — manage customer requests, SLAs, "
        "approvals, queues, organizations, and underlying Jira issues."
    ),
)

ext.secret(
    "jsm_connections",
    "JSON list of connected Jira Service Management sites and encrypted credentials. Managed only through connect_jsm and disconnect_jsm.",
    required=True,
    write_mode="both",
    max_bytes=65536,
    rotation_hint_days=90,
)(lambda: None)


@ext.health_check
async def health_check(ctx) -> dict:
    """Report whether at least one JSM site is configured."""
    raw = await ctx.secrets.get("jsm_connections")
    import json
    try:
        connections = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        connections = []
    if not connections:
        return {"healthy": True, "detail": "No Jira Service Management site connected yet."}
    return {"healthy": True, "detail": f"{len(connections)} site(s) connected."}
