"""Jira Service Management Connector panels."""
from __future__ import annotations

from imperal_sdk import ui

import handlers as h
from app import ext


def _field(label: str, node: ui.UINode) -> ui.UINode:
    return ui.Stack(direction="v", gap=1, align="stretch", children=[
        ui.Text(label, variant="label"),
        node,
    ])


@ext.panel("jsm_sidebar", slot="left", title="Jira Service Management")
async def jsm_sidebar(ctx, **kwargs) -> ui.UINode:
    connections = await h._load_connections(ctx)
    if not connections:
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            ui.Text("Connect your Jira Service Management site", variant="subtitle"),
            ui.Button("Sign in with Atlassian (OAuth 2.0)", variant="primary", size="sm", icon="login"),
            ui.Divider(),
            ui.Text("Or connect via API Token & Email", variant="caption"),
            ui.Form(action="connect_jsm", submit_label="Connect", children=[
                _field("Site label", ui.Input(param_name="label", placeholder="Acme Support")),
                _field("Site URL", ui.Input(param_name="site_url", placeholder="https://acme.atlassian.net")),
                _field("Email", ui.Input(param_name="email", placeholder="agent@acme.com")),
                _field("API token", ui.Input(param_name="api_token", placeholder="Atlassian API token")),
            ]),
            ui.Button("How do I get an API token?", variant="ghost", size="sm", icon="HelpCircle",
                      on_click=ui.Call("__panel__jsm_connect_help")),
        ])
    conn = connections[0]
    label = conn.get("label") or conn.get("site_url", "")
    return ui.Stack(direction="v", gap=2, align="stretch", children=[
        ui.Text(label, variant="subtitle"),
        ui.Divider(),
        ui.Button("My requests", variant="ghost", on_click=ui.Call("__panel__jsm_center", view="requests")),
        ui.Button("Queues", variant="ghost", on_click=ui.Call("__panel__jsm_center", view="queues")),
        ui.Button("Approvals", variant="ghost", on_click=ui.Call("__panel__jsm_center", view="approvals")),
        ui.Button("Organizations", variant="ghost", on_click=ui.Call("__panel__jsm_center", view="organizations")),
        ui.Button("Issue search (JQL)", variant="ghost", on_click=ui.Call("__panel__jsm_center", view="search")),
        ui.Divider(),
        ui.Button("App settings", variant="ghost", icon="settings", on_click=ui.Call("__panel__jsm_settings")),
    ])


@ext.panel("jsm_connect_help", slot="overlay", title="Connecting Jira Service Management")
async def jsm_connect_help(ctx, **kwargs) -> ui.UINode:
    return ui.Stack(direction="v", gap=2, align="stretch", children=[
        ui.Header(text="How to get an Atlassian API token", level=2),
        ui.Text("Open id.atlassian.com/manage-profile/security/api-tokens while logged in as the account you want this connector to act as.", variant="body"),
        ui.Text("Click 'Create API token', give it a label like 'Imperal', and copy the generated token immediately \u2014 Atlassian only shows it once.", variant="body"),
        ui.Text("Use the same account's email address alongside the token here. The site URL is your Jira Cloud address, e.g. 'https://acme.atlassian.net'.", variant="body"),
        ui.Callout(text="Credentials are stored encrypted and used only to call your site's Jira Service Desk and Platform APIs on your behalf.", type="info"),
    ])


@ext.panel("jsm_center", slot="center", title="Jira Service Management", icon="Ticket", center_overlay=True)
async def jsm_center(ctx, view: str = "requests", **kwargs) -> ui.UINode:
    connections = await h._load_connections(ctx)
    if not connections:
        return ui.Text("Connect a Jira Service Management site first.", variant="body")

    if view == "queues":
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            ui.Header(text="Queues", level=2),
            ui.Form(action="list_service_desks", submit_label="List service desks", children=[]),
            ui.Divider(),
            ui.Form(action="list_queues", submit_label="List queues", children=[
                _field("Service desk ID", ui.Input(param_name="service_desk_id", placeholder="1")),
            ]),
            ui.Divider(),
            ui.Form(action="list_queue_issues", submit_label="View queue backlog", children=[
                _field("Service desk ID", ui.Input(param_name="service_desk_id", placeholder="1")),
                _field("Queue ID", ui.Input(param_name="queue_id", placeholder="10")),
            ]),
        ])

    if view == "approvals":
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            ui.Header(text="Approvals", level=2),
            ui.Form(action="list_request_approvals", submit_label="List approvals", children=[
                _field("Request key", ui.Input(param_name="issue_key", placeholder="HELP-123")),
            ]),
            ui.Divider(),
            ui.Text("Answer an approval", variant="subtitle"),
            ui.Form(action="answer_approval", submit_label="Submit decision", children=[
                _field("Request key", ui.Input(param_name="issue_key", placeholder="HELP-123")),
                _field("Approval ID", ui.Input(param_name="approval_id", placeholder="10")),
                _field("Decision", ui.Select(param_name="decision", options=["approve", "decline"], value="approve")),
            ]),
        ])

    if view == "organizations":
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            ui.Header(text="Organizations", level=2),
            ui.Form(action="list_organizations", submit_label="Refresh", children=[]),
            ui.Divider(),
            ui.Text("Attach an organization to a request", variant="subtitle"),
            ui.Form(action="add_organization_to_request", submit_label="Attach", children=[
                _field("Request key", ui.Input(param_name="issue_key", placeholder="HELP-123")),
                _field("Organization ID", ui.Input(param_name="org_id", placeholder="5")),
            ]),
        ])

    if view == "search":
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            ui.Header(text="Issue search (JQL)", level=2),
            ui.Form(action="search_issues", submit_label="Search", children=[
                _field("JQL query", ui.Input(param_name="jql", placeholder="project = HELP AND status = Open ORDER BY created DESC")),
            ]),
        ])

    # default: requests
    return ui.Stack(direction="v", gap=3, align="stretch", children=[
        ui.Header(text="My requests", level=2, subtitle="Live view of your Jira Service Management site"),
        ui.Form(action="list_requests", submit_label="Refresh", children=[
            _field("Service desk ID (optional)", ui.Input(param_name="service_desk_id", placeholder="1")),
            _field("Status filter (optional)", ui.Select(param_name="status", options=["", "OPEN", "CLOSED"], value="")),
        ]),
        ui.Divider(),
        ui.Text("New request", variant="subtitle"),
        ui.Form(action="create_request", submit_label="Create request", children=[
            _field("Service desk ID", ui.Input(param_name="service_desk_id", placeholder="1")),
            _field("Request type ID", ui.Input(param_name="request_type_id", placeholder="10 (see request types list)")),
            _field("Summary", ui.Input(param_name="summary", placeholder="New laptop for onboarding employee")),
            _field("Description", ui.Textarea(param_name="description", placeholder="Item, quantity, delivery location...")),
        ]),
        ui.Divider(),
        ui.Text("Add comment", variant="subtitle"),
        ui.Form(action="add_request_comment", submit_label="Add comment", children=[
            _field("Request key", ui.Input(param_name="issue_key", placeholder="HELP-123")),
            _field("Comment", ui.Textarea(param_name="body", placeholder="Update on progress or a question for the customer...")),
            _field("Visibility", ui.Select(param_name="public", options=["true", "false"], value="true")),
        ]),
        ui.Divider(),
        ui.Text("Site health", variant="subtitle"),
        ui.Button("Run health audit", variant="secondary", on_click=ui.Call("audit_instance_health")),
    ])