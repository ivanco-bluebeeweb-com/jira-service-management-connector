# Jira Service Management Connector — Connector Discovery

**Discovery date:** 2026-08-24
**Release scope:** maximum functionality against the publicly documented Jira Service
Management (JSM) Cloud REST API + underlying Jira Cloud Platform REST API (per standing
"максимальный функционал" instruction).
**Related task:** BBW Imperal Apps #2437.

## 1. What Jira Service Management actually is

JSM is Atlassian's ITSM product built on top of the core Jira issue-tracking engine.
Every service desk ticket is a **Jira issue** (of an issue type belonging to a service
desk's request-type scheme) living in a **project** of type `service_desk`. JSM adds a
dedicated **Service Desk API** layer (`/rest/servicedeskapi/*`) on top of the generic
Jira Platform API (`/rest/api/3/*`) for customer-facing concepts: request types, SLAs,
customers/organizations, queues, approvals, and knowledge base linking (via Confluence).

## 2. Chosen integration surface

Two complementary REST APIs, both Cloud-only (v1 releases target Jira Cloud, not Data
Center — Cloud is what "maximum functionality" realistically covers since Data Center
uses a different auth/API surface entirely):

- **Jira Service Desk API** `/rest/servicedeskapi/*` — service desks, request types,
  customer requests (create/get/list), request participants, request comments (public vs
  internal), approvals, SLA, queues, organizations, customers.
- **Jira Platform API v3** `/rest/api/3/*` — underlying issue CRUD (since every request
  IS an issue), issue transitions (workflow status changes), issue links, attachments,
  users/groups, projects, priorities/statuses metadata, JQL search (`/search/jql`).

Both are needed because the Service Desk API alone cannot do everything (e.g. JQL search
across requests, generic issue field updates) and the Platform API alone lacks
customer-facing concepts (SLA, request types, approvals, organizations).

## 3. Auth model

**API token + email (Basic Auth)** is Atlassian Cloud's standard integration auth: a
user (ideally a licensed service-desk agent) generates an API token at
id.atlassian.com and authenticates as `Basic base64(email:api_token)` against
`https://<site>.atlassian.net`. **OAuth 2.0 (3LO)** is also offered by Atlassian for
apps distributed via the Marketplace but requires a registered Atlassian Developer app
with a callback URL — heavier to set up for a single-tenant connector, so v1 targets
API token + email as the primary path (matches how Jira/Confluence integrations are
commonly built) with the site URL as a required first-class field (no shared endpoint —
every Atlassian Cloud site has its own `*.atlassian.net` domain).

## 4. Terminology notes

- A "ticket" is a Jira **issue key** (e.g. `HELP-123`), not a numeric or GUID id in
  user-facing contexts — though the REST API also accepts/returns numeric `id`.
- **Request type** != issue type at the API surface customers see: JSM lets an admin
  expose a friendly "Request a new laptop" request type that maps internally to an issue
  type + a specific field subset. Creating a request via the Service Desk API uses
  `serviceDeskId` + `requestTypeId` + `requestFieldValues`, not raw Jira issue fields.
- Comments split into **public** (customer-visible) and **internal** (agent-only) via
  the `public` boolean on `/request/{id}/comment` — a distinction with no equivalent in
  generic Jira issues.
- SLA cycles (time-to-first-response, time-to-resolution) are read via
  `/request/{id}/sla`, entirely separate from Jira's own issue fields.

## 5. Scope decision (Tier 1 = v1)

**Tier 1 (this release):**
- Connect/disconnect (site URL + email + API token, verified via a real Service Desk
  list call before saving).
- Service desks: list.
- Request types: list per service desk.
- Customer requests: list/get/create (via requestFieldValues)/list-participants.
- Request comments: list/create (public and internal).
- Request transitions: list available transitions + perform transition (e.g.
  "Resolve", "Close", "Escalate" depending on workflow).
- Approvals: list + answer (approve/decline) on a request.
- SLA: read SLA info for a request.
- Organizations: list, list customers in an organization, add/remove customer from a
  request.
- Queues: list per service desk + list issues in a queue.
- Underlying Jira issue operations for power users: JQL search, get issue, update
  issue fields, list transitions/priorities/statuses, attachments (upload/list/download),
  issue links.
- Value-add: audit_helpdesk_health (aggregate open requests by SLA breach risk / status
  age across queues).

**Tier 2 (future):** Automation rule management, Assets/Insight (CMDB-equivalent)
objects, Confluence knowledge-base linking, OAuth 2.0 (3LO) as an alternative connect
mode, Data Center/Server API variant.

## 6. Security notes

- Site URL + email + API token stored as one encrypted JSON blob per connection
  (pattern matches ServiceNow/SAP/Oracle connectors in this portfolio).
- No destructive default actions exposed — this connector does not delete issues.
