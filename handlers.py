"""Chat functions for Jira Service Management Connector."""
from __future__ import annotations

import json
import uuid

from imperal_sdk import ActionResult

import jsm_client as jc
from app import chat
from schemas import (
    AddCommentParams, AddOrganizationToRequestParams, AnswerApprovalParams,
    Approval, ApprovalList, AuditHealthParams, BulkOutcome, BulkTransitionParams,
    Comment, CommentList, ConnectJSMParams, ConnectionList, ConnectionRefParams,
    CreateRequestParams, DeleteResult, DisconnectJSMParams, HealthAudit, Issue,
    IssueKeyParams, IssueList, JSMConnection, ListCommentsParams, ListRequestsParams,
    NoParams, Organization, OrganizationIdParams, OrganizationList,
    OrganizationUserList, Participant, ParticipantList, ParticipantsParams,
    QueueIssuesParams, QueueList, Queue, Request, RequestList, RequestType,
    RequestTypeList, SearchIssuesParams, SLAList, ServiceDesk, ServiceDeskList,
    ServiceDeskParams, Transition, TransitionIssueParams, TransitionList,
    UpdateIssueParams,
)

_SECRET_NAME = "jsm_connections"


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(_SECRET_NAME)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


async def _save_connections(ctx, connections: list[dict]) -> None:
    await ctx.secrets.set(_SECRET_NAME, json.dumps(connections))


def _connection_entity(connection: dict) -> JSMConnection:
    label = connection.get("label") or connection.get("site_url", "")
    return JSMConnection(
        id=connection.get("id", ""), title=label, label=label,
        site_url=connection.get("site_url", ""), connected=True,
    )


def _find_connection(connections: list[dict], connection_id: str) -> dict | None:
    if not connections:
        return None
    if not connection_id:
        return connections[0]
    for c in connections:
        if c.get("id") == connection_id:
            return c
    return None


async def _resolve_client(ctx, connection_id: str) -> tuple[dict, jc.JSMClient]:
    connections = await _load_connections(ctx)
    connection = _find_connection(connections, connection_id)
    if not connection:
        raise jc.JSMError("No Jira Service Management site connected. Use connect_jsm first.")
    client = jc.JSMClient(
        site_url=connection.get("site_url", ""),
        email=connection.get("email", ""),
        api_token=connection.get("api_token", ""),
    )
    return connection, client


@chat.function("connect_jsm", "Connect a Jira Service Management (Cloud) site via email + API token, after validating connectivity.", action_type="write", chain_callable=True, data_model=JSMConnection, event="jira-service-management-connector.connect", effects=["jsm.provider.connected"])
async def connect_jsm(ctx, params: ConnectJSMParams) -> ActionResult:
    """Imperal action: connect_jsm."""
    try:
        client = jc.JSMClient(site_url=params.site_url, email=params.email, api_token=params.api_token)
        await client.ping()
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_CONNECT_FAILED", retryable=exc.retryable)
    connections = await _load_connections(ctx)
    connection_id = str(uuid.uuid4())
    connection = {
        "id": connection_id, "label": params.label, "site_url": client.base_url,
        "email": params.email, "api_token": params.api_token,
    }
    connections.append(connection)
    await _save_connections(ctx, connections)
    return ActionResult.success(data=_connection_entity(connection), summary=f"Connected to {client.base_url}.")


@chat.function("disconnect_jsm", "Disconnect a Jira Service Management site: deletes the saved credentials. Nothing in Jira itself is changed.", action_type="write", chain_callable=True, data_model=DeleteResult, event="jira-service-management-connector.disconnect", effects=["jsm.provider.disconnected"])
async def disconnect_jsm(ctx, params: DisconnectJSMParams) -> ActionResult:
    """Imperal action: disconnect_jsm."""
    connections = await _load_connections(ctx)
    remaining = [c for c in connections if c.get("id") != params.connection_id]
    if len(remaining) == len(connections):
        return ActionResult.error("Connection not found.", code="JSM_CONNECTION_NOT_FOUND")
    await _save_connections(ctx, remaining)
    return ActionResult.success(data=DeleteResult(id=params.connection_id, deleted=True), summary="Disconnected.")


@chat.function("list_connections", "List the connected Jira Service Management sites.", action_type="read", chain_callable=True, data_model=ConnectionList, event="jira-service-management-connector.list_connections")
async def list_connections(ctx, params: NoParams) -> ActionResult:
    """Imperal action: list_connections."""
    connections = await _load_connections(ctx)
    return ActionResult.success(data=ConnectionList(connections=[_connection_entity(c) for c in connections]), summary="Connections listed.")


def _to_service_desk(item: dict) -> ServiceDesk:
    project = item.get("projectName", "") or (item.get("_links", {}) or {}).get("self", "")
    return ServiceDesk(id=str(item.get("id", "")), title=item.get("projectName", "") or str(item.get("id", "")), project_name=item.get("projectName", ""), project_key=item.get("projectKey", ""), raw=item)


@chat.function("list_service_desks", "List service desks available on the connected Jira Service Management site.", action_type="read", chain_callable=True, data_model=ServiceDeskList, event="jira-service-management-connector.list_service_desks")
async def list_service_desks(ctx, params: ConnectionRefParams) -> ActionResult:
    """Imperal action: list_service_desks."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_service_desks()
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_SERVICE_DESKS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=ServiceDeskList(service_desks=[_to_service_desk(i) for i in items]), summary="Service desks listed.")


@chat.function("get_service_desk", "Read one service desk in full by id.", action_type="read", chain_callable=True, data_model=ServiceDesk, event="jira-service-management-connector.get_service_desk")
async def get_service_desk(ctx, params: ServiceDeskParams) -> ActionResult:
    """Imperal action: get_service_desk."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.get_service_desk(params.service_desk_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_GET_SERVICE_DESK_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_service_desk(item), summary="Service desk retrieved.")


@chat.function("list_request_types", "List request types configured on one service desk.", action_type="read", chain_callable=True, data_model=RequestTypeList, event="jira-service-management-connector.list_request_types")
async def list_request_types(ctx, params: ServiceDeskParams) -> ActionResult:
    """Imperal action: list_request_types."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_request_types(params.service_desk_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_REQUEST_TYPES_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=RequestTypeList(request_types=[
        RequestType(id=str(i.get("id", "")), title=i.get("name", ""), description=i.get("description", ""), raw=i) for i in items
    ]), summary="Request types listed.")


def _to_request(item: dict) -> Request:
    fields = item.get("requestFieldValues", []) or []
    summary = ""
    for f in fields:
        if f.get("fieldId") == "summary":
            summary = f.get("value", "")
    key = item.get("issueKey", "")
    status = ""
    cur = item.get("currentStatus", {}) or {}
    if isinstance(cur, dict):
        status = cur.get("status", "")
    return Request(issue_key=key, title=key, summary=summary, status=status, service_desk_id=str((item.get("serviceDeskId", "")) or ""), raw=item)


@chat.function("list_requests", "List customer requests on the connected Jira Service Management site, optionally filtered by service desk/owner/status.", action_type="read", chain_callable=True, data_model=RequestList, event="jira-service-management-connector.list_requests")
async def list_requests(ctx, params: ListRequestsParams) -> ActionResult:
    """Imperal action: list_requests."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_requests(service_desk_id=params.service_desk_id, request_owner=params.request_owner, status=params.status, limit=params.limit)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_REQUESTS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=RequestList(requests=[_to_request(i) for i in items]), summary="Requests listed.")


@chat.function("get_request", "Read one customer request in full by issue key.", action_type="read", chain_callable=True, data_model=Request, event="jira-service-management-connector.get_request")
async def get_request(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: get_request."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.get_request(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_GET_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_request(item), summary="Request retrieved.")


@chat.function("create_request", "Create a new customer request on a service desk.", action_type="write", chain_callable=True, data_model=Request, event="jira-service-management-connector.create_request", effects=["create:request"])
async def create_request(ctx, params: CreateRequestParams) -> ActionResult:
    """Imperal action: create_request."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.create_request(params.service_desk_id, params.request_type_id, params.fields, params.raise_on_behalf_of)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_CREATE_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_request(item), summary=f"Request {item.get('issueKey', '')} created.")


@chat.function("list_request_comments", "List comments on a customer request.", action_type="read", chain_callable=True, data_model=CommentList, event="jira-service-management-connector.list_request_comments")
async def list_request_comments(ctx, params: ListCommentsParams) -> ActionResult:
    """Imperal action: list_request_comments."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_request_comments(params.issue_key, public_only=params.public_only)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_COMMENTS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=CommentList(comments=[
        Comment(id=str(i.get("id", "")), body=(i.get("body", "") if isinstance(i.get("body"), str) else ""), public=i.get("public", True), author=(i.get("author", {}) or {}).get("displayName", ""), raw=i) for i in items
    ]), summary="Request comments listed.")


@chat.function("add_request_comment", "Add a comment to a customer request — public (customer-visible) by default, or internal (team-only).", action_type="write", chain_callable=True, data_model=Comment, event="jira-service-management-connector.add_request_comment", effects=["create:comment"])
async def add_request_comment(ctx, params: AddCommentParams) -> ActionResult:
    """Imperal action: add_request_comment."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.add_request_comment(params.issue_key, params.body, public=params.public)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_ADD_COMMENT_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=Comment(id=str(item.get("id", "")), body=params.body, public=params.public, raw=item), summary="Comment added.")


@chat.function("list_request_participants", "List the participants (CC'd customers) on a customer request.", action_type="read", chain_callable=True, data_model=ParticipantList, event="jira-service-management-connector.list_request_participants")
async def list_request_participants(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: list_request_participants."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_request_participants(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_PARTICIPANTS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=ParticipantList(participants=[
        Participant(account_id=i.get("accountId", ""), display_name=i.get("displayName", "")) for i in items
    ]), summary="Request participants listed.")


@chat.function("add_request_participants", "Add participants (CC'd customers) to a customer request.", action_type="write", chain_callable=True, data_model=ParticipantList, event="jira-service-management-connector.add_request_participants", effects=["update:participants"])
async def add_request_participants(ctx, params: ParticipantsParams) -> ActionResult:
    """Imperal action: add_request_participants."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        result = await client.add_request_participants(params.issue_key, params.account_ids)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_ADD_PARTICIPANTS_FAILED", retryable=exc.retryable)
    items = result.get("values", []) if isinstance(result, dict) else []
    return ActionResult.success(data=ParticipantList(participants=[
        Participant(account_id=i.get("accountId", ""), display_name=i.get("displayName", "")) for i in items
    ]), summary="Participants added.")


@chat.function("remove_request_participants", "Remove participants from a customer request.", action_type="write", chain_callable=True, data_model=DeleteResult, event="jira-service-management-connector.remove_request_participants", effects=["update:participants"])
async def remove_request_participants(ctx, params: ParticipantsParams) -> ActionResult:
    """Imperal action: remove_request_participants."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        await client.remove_request_participants(params.issue_key, params.account_ids)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_REMOVE_PARTICIPANTS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=DeleteResult(id=params.issue_key, deleted=True), summary="Participants removed.")


@chat.function("list_request_approvals", "List approvals on a customer request.", action_type="read", chain_callable=True, data_model=ApprovalList, event="jira-service-management-connector.list_request_approvals")
async def list_request_approvals(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: list_request_approvals."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_request_approvals(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_APPROVALS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=ApprovalList(approvals=[
        Approval(id=str(i.get("id", "")), final_decision=i.get("finalDecision", ""), raw=i) for i in items
    ]), summary="Request approvals listed.")


@chat.function("answer_approval", "Approve or decline a pending approval on a customer request.", action_type="write", chain_callable=True, data_model=Approval, event="jira-service-management-connector.answer_approval", effects=["update:approval"])
async def answer_approval(ctx, params: AnswerApprovalParams) -> ActionResult:
    """Imperal action: answer_approval."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.answer_approval(params.issue_key, params.approval_id, params.decision)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_ANSWER_APPROVAL_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=Approval(id=params.approval_id, final_decision=item.get("finalDecision", params.decision), raw=item), summary=f"Approval {params.decision}d.")


@chat.function("get_request_sla", "Read SLA metrics for a customer request.", action_type="read", chain_callable=True, data_model=SLAList, event="jira-service-management-connector.get_request_sla")
async def get_request_sla(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: get_request_sla."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.get_request_sla(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_GET_SLA_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SLAList(slas=items), summary="Request sla retrieved.")


@chat.function("list_queues", "List queues configured on a service desk.", action_type="read", chain_callable=True, data_model=QueueList, event="jira-service-management-connector.list_queues")
async def list_queues(ctx, params: ServiceDeskParams) -> ActionResult:
    """Imperal action: list_queues."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_queues(params.service_desk_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_QUEUES_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=QueueList(queues=[Queue(id=str(i.get("id", "")), title=i.get("name", "")) for i in items]), summary="Queues listed.")


@chat.function("list_queue_issues", "List issues currently sitting in a service desk queue.", action_type="read", chain_callable=True, data_model=IssueList, event="jira-service-management-connector.list_queue_issues")
async def list_queue_issues(ctx, params: QueueIssuesParams) -> ActionResult:
    """Imperal action: list_queue_issues."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_queue_issues(params.service_desk_id, params.queue_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_QUEUE_ISSUES_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=IssueList(issues=[
        Issue(key=i.get("key", ""), title=i.get("key", ""), summary=(i.get("fields", {}) or {}).get("summary", ""), status=((i.get("fields", {}) or {}).get("status", {}) or {}).get("name", ""), raw=i) for i in items
    ]), summary="Queue issues listed.")


@chat.function("list_organizations", "List customer organizations configured on the connected JSM site.", action_type="read", chain_callable=True, data_model=OrganizationList, event="jira-service-management-connector.list_organizations")
async def list_organizations(ctx, params: ConnectionRefParams) -> ActionResult:
    """Imperal action: list_organizations."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_organizations()
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_ORGS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=OrganizationList(organizations=[Organization(id=str(i.get("id", "")), name=i.get("name", ""), raw=i) for i in items]), summary="Organizations listed.")


@chat.function("get_organization", "Read one customer organization in full.", action_type="read", chain_callable=True, data_model=Organization, event="jira-service-management-connector.get_organization")
async def get_organization(ctx, params: OrganizationIdParams) -> ActionResult:
    """Imperal action: get_organization."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.get_organization(params.org_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_GET_ORG_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=Organization(id=str(item.get("id", "")), name=item.get("name", ""), raw=item), summary="Organization retrieved.")


@chat.function("list_organization_users", "List the users belonging to a customer organization.", action_type="read", chain_callable=True, data_model=OrganizationUserList, event="jira-service-management-connector.list_organization_users")
async def list_organization_users(ctx, params: OrganizationIdParams) -> ActionResult:
    """Imperal action: list_organization_users."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_organization_users(params.org_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_ORG_USERS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=OrganizationUserList(users=items), summary="Organization users listed.")


@chat.function("add_organization_to_request", "Attach a customer organization to a request.", action_type="write", chain_callable=True, data_model=DeleteResult, event="jira-service-management-connector.add_organization_to_request", effects=["update:request"])
async def add_organization_to_request(ctx, params: AddOrganizationToRequestParams) -> ActionResult:
    """Imperal action: add_organization_to_request."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        await client.add_organization_to_request(params.issue_key, params.org_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_ADD_ORG_TO_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=DeleteResult(id=params.issue_key, deleted=False), summary="Organization attached to request.")


def _to_issue(item: dict) -> Issue:
    fields = item.get("fields", {}) or {}
    status = (fields.get("status", {}) or {}).get("name", "")
    return Issue(key=item.get("key", ""), title=item.get("key", ""), summary=fields.get("summary", ""), status=status, raw=item)


@chat.function("get_issue", "Read the underlying Jira issue behind a request/ticket in full, including all fields.", action_type="read", chain_callable=True, data_model=Issue, event="jira-service-management-connector.get_issue")
async def get_issue(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: get_issue."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        item = await client.get_issue(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_GET_ISSUE_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_issue(item), summary="Issue retrieved.")


@chat.function("update_issue", "Update selected fields on the underlying Jira issue (e.g. priority, assignee, custom fields).", action_type="write", chain_callable=True, data_model=Issue, event="jira-service-management-connector.update_issue", effects=["update:issue"])
async def update_issue(ctx, params: UpdateIssueParams) -> ActionResult:
    """Imperal action: update_issue."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        await client.update_issue(params.issue_key, params.fields)
        item = await client.get_issue(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_UPDATE_ISSUE_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_issue(item), summary="Issue updated.")


@chat.function("list_transitions", "List available workflow transitions for an issue (the valid next statuses).", action_type="read", chain_callable=True, data_model=TransitionList, event="jira-service-management-connector.list_transitions")
async def list_transitions(ctx, params: IssueKeyParams) -> ActionResult:
    """Imperal action: list_transitions."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.list_issue_transitions(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_LIST_TRANSITIONS_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=TransitionList(transitions=[
        Transition(id=str(i.get("id", "")), title=(i.get("name", "") or i.get("to", {}).get("name", ""))) for i in items
    ]), summary="Transitions listed.")


@chat.function("transition_issue", "Move an issue to a new status via a workflow transition (see list_transitions for valid ids).", action_type="write", chain_callable=True, data_model=Issue, event="jira-service-management-connector.transition_issue", effects=["update:issue"])
async def transition_issue(ctx, params: TransitionIssueParams) -> ActionResult:
    """Imperal action: transition_issue."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        await client.transition_issue(params.issue_key, params.transition_id, comment=params.comment)
        item = await client.get_issue(params.issue_key)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_TRANSITION_ISSUE_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_to_issue(item), summary="Issue transitioned.")


@chat.function("search_issues", "Search issues/requests with a JQL query, e.g. \"project = HELP AND status = Open\".", action_type="read", chain_callable=True, data_model=IssueList, event="jira-service-management-connector.search_issues")
async def search_issues(ctx, params: SearchIssuesParams) -> ActionResult:
    """Imperal action: search_issues."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        items = await client.search_issues(params.jql, limit=params.limit)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_SEARCH_ISSUES_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=IssueList(issues=[_to_issue(i) for i in items]), summary="Search issues done.")


@chat.function("bulk_transition_issues", "Transition several issues to the same workflow status in one call, by explicit issue keys.", action_type="write", chain_callable=True, data_model=BulkOutcome, event="jira-service-management-connector.bulk_transition_issues", effects=["update:issue"])
async def bulk_transition_issues(ctx, params: BulkTransitionParams) -> ActionResult:
    """Imperal action: bulk_transition_issues."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_RESOLVE_CLIENT_FAILED", retryable=exc.retryable)
    succeeded, failed = [], []
    for key in params.issue_keys:
        try:
            await client.transition_issue(key, params.transition_id)
            succeeded.append(key)
        except jc.JSMError as exc:
            failed.append({"issue_key": key, "error": str(exc)})
    return ActionResult.success(data=BulkOutcome(succeeded=succeeded, failed=failed), summary=f"{len(succeeded)} transitioned, {len(failed)} failed.")


@chat.function("audit_instance_health", "Build one aggregated health report across the connected Jira Service Management site: open requests, SLA breaches, and pending approvals.", action_type="read", chain_callable=True, data_model=HealthAudit, event="jira-service-management-connector.audit_instance_health")
async def audit_instance_health(ctx, params: AuditHealthParams) -> ActionResult:
    """Imperal action: audit_instance_health."""
    try:
        _, client = await _resolve_client(ctx, params.connection_id)
        desks = await client.list_service_desks()
        open_requests = await client.list_requests(status="OPEN", limit=100)
    except jc.JSMError as exc:
        return ActionResult.error(str(exc), code="JSM_AUDIT_FAILED", retryable=exc.retryable)
    breached = 0
    pending_approvals = 0
    for item in open_requests[:25]:
        key = item.get("issueKey", "")
        if not key:
            continue
        try:
            slas = await client.get_request_sla(key)
            for sla in slas:
                for cycle in (sla.get("completedCycles", []) or []) + ([sla.get("ongoingCycle")] if sla.get("ongoingCycle") else []):
                    if cycle and cycle.get("breached"):
                        breached += 1
            approvals = await client.list_request_approvals(key)
            pending_approvals += sum(1 for a in approvals if a.get("finalDecision") == "PENDING" or not a.get("finalDecision"))
        except jc.JSMError:
            continue
    return ActionResult.success(data=HealthAudit(
        total_open_requests=len(open_requests),
        breached_sla_count=breached,
        pending_approvals_count=pending_approvals,
        service_desk_count=len(desks),
        raw={"sampled_requests": min(len(open_requests), 25)},
    ), summary=f"{len(desks)} service desk(s), {len(open_requests)} open request(s), {breached} SLA breach(es) found in sample.")
