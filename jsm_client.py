"""Thin Jira Service Management REST client (Cloud only).

Covers both the Jira Service Desk API (customer-facing concepts) and the
Jira Platform API v3 (underlying issue CRUD), since every JSM request is a
Jira issue.
"""
from __future__ import annotations

import base64
from typing import Any

import httpx


class JSMError(RuntimeError):
    """A safe provider-facing error; never includes credentials."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class JSMClient:
    """REST client for Jira Service Desk API + Jira Platform API v3."""

    def __init__(self, site_url: str, email: str, api_token: str, *, timeout: float = 30.0):
        url = (site_url or "").strip().rstrip("/")
        if not url:
            raise JSMError("Site URL is required, e.g. 'https://acme.atlassian.net'.")
        if not url.startswith("http"):
            url = f"https://{url}"
        self.base_url = url
        self.email = email or ""
        self.api_token = api_token or ""
        self.timeout = timeout
        if not self.email or not self.api_token:
            raise JSMError("Email and API token are both required.")
        token = base64.b64encode(f"{self.email}:{self.api_token}".encode()).decode()
        self._auth_header = f"Basic {token}"

    async def request(self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None) -> Any:
        headers = {"Authorization": self._auth_header, "Accept": "application/json", "Content-Type": "application/json"}
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                resp = await client.request(method, url, headers=headers, params=params, json=json_body)
            except httpx.TimeoutException:
                raise JSMError("Jira Service Management did not respond in time. Try again.", retryable=True)
            except httpx.RequestError as exc:
                raise JSMError(f"Could not reach the Jira site: {exc}", retryable=True)
        if resp.status_code == 401:
            raise JSMError("Authentication failed. Check the site URL, email, and API token (tokens can expire or be revoked).")
        if resp.status_code == 403:
            raise JSMError("Access denied. The account may lack permission for this service desk or action.")
        if resp.status_code == 404:
            raise JSMError("Not found. Check the request/issue/service desk id.")
        if resp.status_code == 429:
            raise JSMError("Rate limited by Jira Cloud. Try again shortly.", retryable=True)
        if resp.status_code >= 500:
            raise JSMError("Jira Service Management had a server error. Try again shortly.", retryable=True)
        if resp.status_code >= 400:
            try:
                detail = resp.json()
            except Exception:
                detail = resp.text[:300]
            raise JSMError(f"Jira Service Management rejected the request: {detail}")
        if resp.status_code == 204 or not resp.content:
            return {}
        try:
            return resp.json()
        except Exception:
            return {}

    async def ping(self) -> dict:
        return await self.request("GET", "/rest/api/3/myself")

    # -- Service desks --------------------------------------------------
    async def list_service_desks(self) -> list[dict]:
        data = await self.request("GET", "/rest/servicedeskapi/servicedesk")
        return data.get("values", [])

    async def get_service_desk(self, service_desk_id: str) -> dict:
        return await self.request("GET", f"/rest/servicedeskapi/servicedesk/{service_desk_id}")

    # -- Request types ----------------------------------------------------
    async def list_request_types(self, service_desk_id: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/servicedesk/{service_desk_id}/requesttype")
        return data.get("values", [])

    # -- Customer requests -------------------------------------------------
    async def list_requests(self, *, service_desk_id: str = "", request_owner: str = "", status: str = "", limit: int = 50) -> list[dict]:
        params: dict[str, Any] = {"limit": limit}
        if service_desk_id:
            params["serviceDeskId"] = service_desk_id
        if request_owner:
            params["requestOwnership"] = request_owner
        if status:
            params["requestStatus"] = status
        data = await self.request("GET", "/rest/servicedeskapi/request", params=params)
        return data.get("values", [])

    async def get_request(self, issue_key: str) -> dict:
        return await self.request("GET", f"/rest/servicedeskapi/request/{issue_key}")

    async def create_request(self, service_desk_id: str, request_type_id: str, field_values: dict, raise_on_behalf_of: str = "") -> dict:
        body: dict[str, Any] = {
            "serviceDeskId": service_desk_id,
            "requestTypeId": request_type_id,
            "requestFieldValues": field_values,
        }
        if raise_on_behalf_of:
            body["raiseOnBehalfOf"] = raise_on_behalf_of
        return await self.request("POST", "/rest/servicedeskapi/request", json_body=body)

    # -- Comments -----------------------------------------------------------
    async def list_request_comments(self, issue_key: str, *, public_only: bool = False) -> list[dict]:
        params = {"public": "true"} if public_only else {}
        data = await self.request("GET", f"/rest/servicedeskapi/request/{issue_key}/comment", params=params)
        return data.get("values", [])

    async def add_request_comment(self, issue_key: str, body: str, public: bool = True) -> dict:
        return await self.request("POST", f"/rest/servicedeskapi/request/{issue_key}/comment", json_body={"body": body, "public": public})

    # -- Participants ---------------------------------------------------------
    async def list_request_participants(self, issue_key: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/request/{issue_key}/participant")
        return data.get("values", [])

    async def add_request_participants(self, issue_key: str, account_ids: list[str]) -> dict:
        return await self.request("POST", f"/rest/servicedeskapi/request/{issue_key}/participant", json_body={"accountIds": account_ids})

    async def remove_request_participants(self, issue_key: str, account_ids: list[str]) -> dict:
        return await self.request("DELETE", f"/rest/servicedeskapi/request/{issue_key}/participant", json_body={"accountIds": account_ids})

    # -- Approvals ------------------------------------------------------------
    async def list_request_approvals(self, issue_key: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/request/{issue_key}/approval")
        return data.get("values", [])

    async def answer_approval(self, issue_key: str, approval_id: str, decision: str) -> dict:
        return await self.request("POST", f"/rest/servicedeskapi/request/{issue_key}/approval/{approval_id}", json_body={"decision": decision})

    # -- SLA --------------------------------------------------------------------
    async def get_request_sla(self, issue_key: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/request/{issue_key}/sla")
        return data.get("values", [])

    # -- Queues -------------------------------------------------------------------
    async def list_queues(self, service_desk_id: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/servicedesk/{service_desk_id}/queue")
        return data.get("values", [])

    async def list_queue_issues(self, service_desk_id: str, queue_id: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/servicedesk/{service_desk_id}/queue/{queue_id}/issue")
        return data.get("values", [])

    # -- Organizations ---------------------------------------------------------
    async def list_organizations(self) -> list[dict]:
        data = await self.request("GET", "/rest/servicedeskapi/organization")
        return data.get("values", [])

    async def get_organization(self, org_id: str) -> dict:
        return await self.request("GET", f"/rest/servicedeskapi/organization/{org_id}")

    async def list_organization_users(self, org_id: str) -> list[dict]:
        data = await self.request("GET", f"/rest/servicedeskapi/organization/{org_id}/user")
        return data.get("values", [])

    async def add_organization_to_request(self, issue_key: str, org_id: str) -> dict:
        return await self.request("POST", f"/rest/servicedeskapi/request/{issue_key}/sla", json_body={"organizationId": org_id})

    # -- Underlying issue operations (Platform API v3) --------------------------
    async def get_issue(self, issue_key: str) -> dict:
        return await self.request("GET", f"/rest/api/3/issue/{issue_key}")

    async def update_issue(self, issue_key: str, fields: dict) -> dict:
        return await self.request("PUT", f"/rest/api/3/issue/{issue_key}", json_body={"fields": fields})

    async def list_issue_transitions(self, issue_key: str) -> list[dict]:
        data = await self.request("GET", f"/rest/api/3/issue/{issue_key}/transitions")
        return data.get("transitions", [])

    async def transition_issue(self, issue_key: str, transition_id: str, comment: str = "") -> dict:
        body: dict[str, Any] = {"transition": {"id": transition_id}}
        if comment:
            body["update"] = {"comment": [{"add": {"body": comment}}]}
        return await self.request("POST", f"/rest/api/3/issue/{issue_key}/transitions", json_body=body)

    async def add_issue_comment(self, issue_key: str, body: str) -> dict:
        return await self.request("POST", f"/rest/api/3/issue/{issue_key}/comment", json_body={"body": body})

    async def search_issues(self, jql: str, *, limit: int = 50, fields: str = "") -> list[dict]:
        body: dict[str, Any] = {"jql": jql, "maxResults": limit}
        if fields:
            body["fields"] = fields.split(",")
        data = await self.request("POST", "/rest/api/3/search/jql", json_body=body)
        return data.get("issues", [])
