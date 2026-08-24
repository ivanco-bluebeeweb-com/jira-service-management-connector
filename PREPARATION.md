# Jira Service Management Connector — Preparation

**Version:** 0.1.0 (planning)
**Date:** 2026-08-24
**Related task:** BBW Imperal Apps #2437
**Scope decision:** maximum feasible capability against the publicly documented Jira
Service Desk API + Jira Platform API v3, Cloud only (per standing "максимальный
функционал" instruction).

## 1. App passport

**Name:** Jira Service Management Connector
**One-line purpose:** Connect your own Jira Service Management (Cloud) site to manage
customer requests, SLAs, approvals, queues, organizations, and the underlying Jira
issues behind every service desk ticket.

**What it is not:**
- Not a Jira Data Center connector — auth and API surface differ from Cloud; out of
  v1 scope.
- Not a Confluence knowledge-base connector — JSM's knowledge base features (linked
  Confluence articles) are read-referenced only where the Service Desk API exposes them
  directly; deep Confluence content management is a separate product.
- Not a Jira admin/configuration tool — does not create service desks, request-type
  schemes, or SLA definitions (Cloud APIs for this are limited/admin-only); manages the
  operational data flowing through an already-configured service desk.

## 2. Human problem

> A service desk agent, ITSM admin, or customer support lead using Jira Service
> Management needs to triage customer requests, track SLA breaches, action approvals,
> and manage queues without living inside the Jira web UI all day.

### Personas
| Persona | Trigger | Value |
|---|---|---|
| Service desk agent | "What's the status of my assigned requests?" | Fast queue/request lookup + comment/transition without switching apps |
| ITSM admin | Needs a portfolio view of SLA breaches across service desks | audit_service_desk_health value-add report |
| Approver (manager) | Has pending change/access approvals waiting | list_approvals + answer_approval |
| Support lead | Needs to see queue backlog and workload by agent | list_queue_issues, list_organizations |

## 3. Capability tiers

**Tier 1 (this release — full commitment per "максимум"):**
- connect_jsm / disconnect_jsm / list_connections
- Service desks: list_service_desks, get_service_desk
- Request types: list_request_types, get_request_type_fields
- Customer requests: list_requests, get_request, create_request, list_my_requests
- Comments: list_request_comments, add_request_comment (public vs internal/jsdPublic
  flag — critical distinction per Discovery)
- Participants: list_request_participants, add_request_participant,
  remove_request_participant
- Approvals: list_request_approvals, answer_approval (approve/decline)
- SLA: get_request_sla (time-to-first-response / time-to-resolution metrics)
- Queues: list_queues, list_queue_issues
- Organizations: list_organizations, get_organization, list_organization_users,
  add_organization_to_request
- Customers: list_customers (via Platform API users), add_customer_to_service_desk
- Underlying issue operations (Platform API v3, since every request is an issue):
  get_issue, update_issue, transition_issue, list_issue_transitions, add_issue_comment,
  list_issue_attachments, upload_issue_attachment, search_issues (JQL)
- Value-add: audit_service_desk_health (open requests by status, SLA breaches, unassigned
  queue backlog)
- Bulk: bulk_transition_issues, bulk_add_comments

**Tier 2 (future):** Automation rule management, request-type/field-scheme authoring,
Confluence KB article linking, Insight/Assets object management.

## 4. Auth & security

**API token + email (Basic Auth over HTTPS)** — the only practical Cloud REST auth for
a personal/integration-user connection (OAuth 3LO requires an Atlassian marketplace app
registration + user consent flow, out of scope for a direct-connect style connector,
matching the pattern already used by simpler token-based connectors in the portfolio).

Requires explicit `site_url` (e.g. `https://acme.atlassian.net`) since Jira Cloud sites
are tenant-specific subdomains, not a shared endpoint — same shape as ServiceNow's
per-instance host requirement.

No destructive-by-default actions. `remove_request_participant` and
`bulk_transition_issues` are the closest to state-changing risk but are reversible
(participants can be re-added, transitions can usually be reversed via workflow) —
flagged clearly in their own descriptions per `APP_SAFETY_CHECKLIST.md`.

## 5. Pricing intent (set before submission per standing rule)

Read-heavy tools (list/get) priced modestly; write tools (create/update/transition/
comment/approve) priced higher; audit report priced at a premium tier;
connect/disconnect/list_connections free — mirrors the pricing shape already applied to
ServiceNow/SAP/Oracle/Dynamics/Infor connectors.
