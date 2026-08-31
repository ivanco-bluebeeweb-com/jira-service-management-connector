"""Pydantic input contracts and SDL result entities for Jira Service Management Connector."""
from __future__ import annotations

from imperal_sdk import sdl
from pydantic import BaseModel, Field


class NoParams(BaseModel):
    pass


class ConnectionRefParams(BaseModel):
    connection_id: str = Field("", description="Optional saved JSM site connection ID. Omit to use the first connected site.")


class ConnectJSMParams(BaseModel):
    label: str = Field("", description="Friendly site label, e.g. 'Acme Support'.")
    site_url: str = Field(..., description="Jira Cloud site URL, e.g. 'https://acme.atlassian.net'.")
    email: str = Field(..., description="Atlassian account email used to create the API token.")
    api_token: str = Field(..., description="Atlassian API token (created at id.atlassian.com/manage-profile/security/api-tokens).")


class DisconnectJSMParams(ConnectionRefParams):
    connection_id: str = Field(..., description="Saved JSM site connection ID to remove from Imperal.")


class ServiceDeskParams(ConnectionRefParams):
    service_desk_id: str = Field(..., description="Service desk id.")


class ListRequestsParams(ConnectionRefParams):
    service_desk_id: str = Field("", description="Optional service desk id filter.")
    request_owner: str = Field("", description="Optional account id filter — requests raised by this customer.")
    status: str = Field("", description="Optional status filter, e.g. 'OPEN', 'CLOSED'.")
    limit: int = Field(50, description="Max records to return.")


class IssueKeyParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key, e.g. 'HELP-123'.")


class AddCommentParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key, e.g. 'HELP-123'.")
    body: str = Field(..., description="Comment text.")
    public: bool = Field(True, description="True = visible to the customer, False = internal team-only note.")


class ListCommentsParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key.")
    public_only: bool = Field(False, description="If True, only return customer-visible comments.")


class ParticipantsParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key.")
    account_ids: list[str] = Field(..., description="Atlassian account ids of the participants to add/remove.")


class AnswerApprovalParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key.")
    approval_id: str = Field(..., description="Approval id (see list_request_approvals).")
    decision: str = Field(..., description="Decision: 'approve' or 'decline'.")


class QueueIssuesParams(ConnectionRefParams):
    service_desk_id: str = Field(..., description="Service desk id.")
    queue_id: str = Field(..., description="Queue id (see list_queues).")


class OrganizationIdParams(ConnectionRefParams):
    org_id: str = Field(..., description="Organization id.")


class AddOrganizationToRequestParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue/request key.")
    org_id: str = Field(..., description="Organization id to attach to the request.")


class UpdateIssueParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue key, e.g. 'HELP-123'.")
    fields: dict = Field(..., description="Jira field name/value pairs to update.")


class TransitionIssueParams(ConnectionRefParams):
    issue_key: str = Field(..., description="Issue key.")
    transition_id: str = Field(..., description="Transition id (see list_transitions).")
    comment: str = Field("", description="Optional comment to add while transitioning.")


class SearchIssuesParams(ConnectionRefParams):
    jql: str = Field(..., description="JQL query, e.g. 'project = HELP AND status = Open'.")
    limit: int = Field(50, description="Max records to return.")


class BulkTransitionParams(ConnectionRefParams):
    issue_keys: list[str] = Field(..., description="Issue keys to transition.")
    transition_id: str = Field(..., description="Transition id to apply to every issue.")


class CreateRequestParams(ConnectionRefParams):
    service_desk_id: str = Field(..., description="Service desk id to raise the request against.")
    request_type_id: str = Field(..., description="Request type id (see list_request_types).")
    fields: dict = Field(..., description="Request field values, e.g. {'summary': '...', 'description': '...'}.")
    raise_on_behalf_of: str = Field("", description="Optional account id to raise the request on behalf of a customer.")


class AuditHealthParams(ConnectionRefParams):
    pass


# ---------------------------------------------------------------------------
# SDL result entities
# ---------------------------------------------------------------------------


class JSMConnection(sdl.Entity):
    id: str
    title: str
    label: str
    site_url: str
    connected: bool = True


class ConnectionList(sdl.Entity):
    id: str = ""
    title: str = ""
    connections: list[JSMConnection] = []


class DeleteResult(sdl.Entity):
    title: str = ""
    id: str
    deleted: bool = True


class ServiceDesk(sdl.Entity):
    id: str
    title: str
    project_name: str = ""
    project_key: str = ""
    raw: dict = {}


class ServiceDeskList(sdl.Entity):
    id: str = ""
    title: str = ""
    service_desks: list[ServiceDesk] = []


class RequestType(sdl.Entity):
    id: str
    title: str
    description: str = ""
    raw: dict = {}


class RequestTypeList(sdl.Entity):
    id: str = ""
    title: str = ""
    request_types: list[RequestType] = []


class Request(sdl.Entity):
    id: str = ""
    issue_key: str
    title: str
    summary: str = ""
    status: str = ""
    service_desk_id: str = ""
    raw: dict = {}


class RequestList(sdl.Entity):
    id: str = ""
    title: str = ""
    requests: list[Request] = []


class Comment(sdl.Entity):
    id: str
    title: str = ""
    body: str = ""
    public: bool = True
    author: str = ""
    raw: dict = {}


class CommentList(sdl.Entity):
    id: str = ""
    title: str = ""
    comments: list[Comment] = []


class Participant(sdl.Entity):
    id: str = ""
    account_id: str
    title: str = ""
    display_name: str = ""


class ParticipantList(sdl.Entity):
    id: str = ""
    title: str = ""
    participants: list[Participant] = []


class Approval(sdl.Entity):
    id: str
    title: str = ""
    final_decision: str = ""
    raw: dict = {}


class ApprovalList(sdl.Entity):
    id: str = ""
    title: str = ""
    approvals: list[Approval] = []


class SLAList(sdl.Entity):
    id: str = ""
    title: str = ""
    slas: list[dict] = []


class Queue(sdl.Entity):
    id: str
    title: str


class QueueList(sdl.Entity):
    id: str = ""
    title: str = ""
    queues: list[Queue] = []


class Organization(sdl.Entity):
    title: str = ""
    id: str
    name: str
    raw: dict = {}


class OrganizationList(sdl.Entity):
    id: str = ""
    title: str = ""
    organizations: list[Organization] = []


class OrganizationUserList(sdl.Entity):
    id: str = ""
    title: str = ""
    users: list[dict] = []


class Issue(sdl.Entity):
    id: str = ""
    issue_key: str
    title: str
    summary: str = ""
    status: str = ""
    raw: dict = {}


class IssueList(sdl.Entity):
    id: str = ""
    title: str = ""
    issues: list[Issue] = []


class Transition(sdl.Entity):
    id: str
    title: str


class TransitionList(sdl.Entity):
    id: str = ""
    title: str = ""
    transitions: list[Transition] = []


class HealthAudit(sdl.Entity):
    id: str = "audit"
    title: str = "JSM health audit"
    total_open_requests: int = 0
    breached_sla_count: int = 0
    pending_approvals_count: int = 0
    service_desk_count: int = 0
    raw: dict = {}


class BulkOutcome(sdl.Entity):
    id: str = "bulk"
    title: str = "Bulk operation result"
    succeeded: list[str] = []
    failed: list[dict] = []
