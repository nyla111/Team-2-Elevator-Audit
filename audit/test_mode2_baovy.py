"""Mode 2 (SEC-2.x) reproduction tests for BUG-07 and BUG-34 to BUG-39.

Each test asserts the behaviour the SRS expects. A FAILED test means the bug
is reproduced on the tested commit; a PASSED test means it is not.

Run from the repository root against a seeded PostgreSQL database:

    python -m pytest audit/test_mode2_baovy.py -v -p no:cacheprovider
"""
from __future__ import annotations

import asyncio
from datetime import timedelta

from acs.cab_accesscontrol import CabAccessControl
from acs.enums import AuditActionType, CredentialAction, DenialReason, UserRole
from acs.logs import Logging
from acs.payloads import CardSwipePayload
from api import app
from db import DbConnectionPool
from simulation.clock import MORNING_PEAK_BASE_TIME
from tests.conftest import (
    api_test_session,
    bearer,
    login_dashboard,
    seed_user_row,
)

MANAGE = "/api/v1/acs/credentials/manage"
SWIPE = "/api/v1/acs/auth/cab/swipe"
DEST = "/api/v1/acs/cab/destination"


async def _audit_actions(target_id: str) -> list[str]:
    async with DbConnectionPool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT action_type FROM audit_log_chain WHERE target_id = $1 ORDER BY log_index",
            target_id,
        )
    return [r["action_type"] for r in rows]


async def _status(credential_id: str) -> str:
    async with DbConnectionPool.acquire() as conn:
        return await conn.fetchval(
            "SELECT status FROM credentials WHERE credential_id = $1", credential_id
        )


async def _issue_resident(client, token: str, cred: str, floor: int = 12) -> None:
    uid = await seed_user_row(full_name=cred, role=UserRole.RESIDENT, assigned_floor=floor)
    resp = await client.post(
        MANAGE,
        headers=bearer(token),
        json_body={"action": "ISSUE", "target_user_id": uid, "target_credential_id": cred},
    )
    assert resp.status_code == 200, resp.text


def test_bug07_destination_rejects_out_of_range_origin_floor() -> None:
    """BUG-07 (SEC-2.10): origin_floor=99 must be rejected as malformed.

    Input matches issue #13. With requested_floor=12 instead of -1 the same
    origin returns 503 DB_FAIL_CLOSED (an internal error, not a validation
    rejection).
    """

    async def scenario() -> None:
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            await _issue_resident(client, token, "M2-B07")
            swipe = await client.post(
                SWIPE, json_body={"elevator_id": "E1", "credential_id": "M2-B07", "origin_floor": 1}
            )
            assert swipe.status_code == 200, swipe.text
            resp = await client.post(
                DEST, json_body={"elevator_id": "E1", "origin_floor": 99, "requested_floor": -1}
            )
            print("BUG-07 actual:", resp.status_code, resp.json().get("reason_code"))
            assert resp.status_code != 200, "origin_floor=99 was accepted"

    asyncio.run(scenario())


def test_bug34_visitor_pass_exact_expiry_returns_card_expired() -> None:
    """BUG-34 (SEC-2.22): a swipe exactly at expires_at returns CARD_EXPIRED and audits it.

    The swipe is validated directly at the credential's own timestamps, as the
    car reader would do, without first calling the clock-tick endpoint (the
    tick runs a bulk expiry sweep that hides the defect). A 5 s lock_timeout
    stops the test from hanging: without it the swipe blocks on the
    audit_log_chain row lock that its own transaction already holds.
    """

    async def scenario() -> None:
        await DbConnectionPool.init_pool(server_settings={"lock_timeout": "5000"})
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            resp = await client.post(
                MANAGE,
                headers=bearer(token),
                json_body={
                    "action": CredentialAction.ISSUE_VISITOR_PASS.value,
                    "target_credential_id": "M2-VIS-34",
                    "payload_details": {
                        "full_name": "Visitor 34",
                        "allowed_floors": [9],
                        "duration_seconds": 60,
                    },
                },
            )
            assert resp.status_code == 200, resp.text
            async with DbConnectionPool.acquire() as conn:
                expires_at = await conn.fetchval(
                    "SELECT expires_at FROM credentials WHERE credential_id = 'M2-VIS-34'"
                )

            before = await CabAccessControl.validate_card_swipe(
                CardSwipePayload(
                    elevator_id="E1",
                    credential_id="M2-VIS-34",
                    timestamp=expires_at - timedelta(microseconds=1),
                )
            )
            assert before.allowed, before
            at_expiry = await CabAccessControl.validate_card_swipe(
                CardSwipePayload(elevator_id="E1", credential_id="M2-VIS-34", timestamp=expires_at)
            )
            status = await _status("M2-VIS-34")
            actions = await _audit_actions("M2-VIS-34")
            print("BUG-34 actual:", at_expiry.reason_code, status, actions)
            assert at_expiry.reason_code == DenialReason.CARD_EXPIRED
            assert status == "EXPIRED"
            assert AuditActionType.VISITOR_PASS_EXPIRED in actions

    asyncio.run(scenario())


def test_bug35_policy_command_endpoint_exists() -> None:
    """BUG-35 (SEC-2.9/SEC-2.11): the API should expose a policy-command route."""
    paths = list(app.openapi()["paths"])
    policy = [p for p in paths if "policy" in p.lower()]
    print("BUG-35 actual: policy paths =", policy)
    assert policy, "no OpenAPI path contains 'policy'"


def test_bug36_tail_deletion_is_detected() -> None:
    """BUG-36 (SEC-2.12): deleting the last audit record must fail verification."""

    async def scenario() -> None:
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            for i in range(3):
                await _issue_resident(client, token, f"M2-B36-{i}")
            async with DbConnectionPool.acquire() as conn:
                before = await conn.fetchval("SELECT count(*) FROM audit_log_chain")
                await conn.execute(
                    "DELETE FROM audit_log_chain WHERE log_index = (SELECT max(log_index) FROM audit_log_chain)"
                )
            result = await Logging.verify_audit_chain()
            print(
                f"BUG-36 actual: records {before} -> {before - 1}, passed={result.passed}, "
                f"inspected={result.total_records_inspected}"
            )
            assert result.passed is False, "truncated chain reported as intact"

    asyncio.run(scenario())


def test_bug37_authorization_events_filter_by_user_id() -> None:
    """BUG-37 (SEC-2.13): user_id filter must restrict authorization-event search."""

    async def scenario() -> None:
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            uid_a = await seed_user_row(full_name="User A", role=UserRole.RESIDENT, assigned_floor=10)
            uid_b = await seed_user_row(full_name="User B", role=UserRole.RESIDENT, assigned_floor=11)
            for uid, cred in ((uid_a, "M2-B37-A"), (uid_b, "M2-B37-B")):
                r = await client.post(
                    MANAGE,
                    headers=bearer(token),
                    json_body={"action": "ISSUE", "target_user_id": uid, "target_credential_id": cred},
                )
                assert r.status_code == 200, r.text
                await client.post(
                    MANAGE,
                    headers=bearer(token),
                    json_body={"action": "REVOKE", "target_credential_id": cred},
                )
                await client.post(
                    SWIPE, json_body={"elevator_id": "E1", "credential_id": cred, "origin_floor": 1}
                )
            resp = await client.get(
                "/api/v1/acs/logs/authorization-events",
                headers=bearer(token),
                params={"user_id": uid_a},
            )
            assert resp.status_code == 200, resp.text
            creds = {item.get("credential_id") for item in resp.json()["items"]}
            print("BUG-37 actual: credentials returned for user_id=A ->", sorted(creds))
            assert creds <= {"M2-B37-A"}, "events for another user were returned"

    asyncio.run(scenario())


def test_bug38_rejected_reinstatement_is_audited() -> None:
    """BUG-38 (SEC-2.8/SEC-2.11): rejected REINSTATE of a REVOKED card is audited."""

    async def scenario() -> None:
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            cred = "M2-B38"
            await _issue_resident(client, token, cred)
            for action in ("SUSPEND", "REINSTATE", "SUSPEND", "REVOKE"):
                r = await client.post(
                    MANAGE,
                    headers=bearer(token),
                    json_body={"action": action, "target_credential_id": cred},
                )
                assert r.status_code == 200, (action, r.text)
            before = await _audit_actions(cred)
            rejected = await client.post(
                MANAGE,
                headers=bearer(token),
                json_body={"action": "REINSTATE", "target_credential_id": cred},
            )
            after = await _audit_actions(cred)
            print(
                "BUG-38 actual:", rejected.status_code, rejected.json().get("reason_code"),
                await _status(cred), "audit rows", len(before), "->", len(after),
            )
            assert rejected.status_code == 409
            assert await _status(cred) == "REVOKED"
            assert len(after) > len(before), "rejected REINSTATE left no audit row"

    asyncio.run(scenario())


def test_bug39_maintenance_conflict_rejection_is_audited() -> None:
    """BUG-39 (SEC-2.8): destination rejected because the car is in maintenance is audited."""

    async def scenario() -> None:
        async with api_test_session(base_time=MORNING_PEAK_BASE_TIME) as client:
            token = await login_dashboard(client, "ADMIN-CARD-0001")
            cred = "M2-B39"
            await _issue_resident(client, token, cred)
            m = await client.post(
                "/api/v1/acs/fleet/maintenance",
                headers=bearer(token),
                json_body={"elevator_id": "E2", "operation_type": "ENTER_MAINTENANCE"},
            )
            assert m.status_code == 200, m.text
            async with DbConnectionPool.acquire() as conn:
                before = await conn.fetchval("SELECT max(log_index) FROM audit_log_chain")
            swipe = await client.post(
                SWIPE, json_body={"elevator_id": "E2", "credential_id": cred, "origin_floor": 1}
            )
            assert swipe.status_code == 200, swipe.text
            dest = await client.post(
                DEST, json_body={"elevator_id": "E2", "origin_floor": 1, "requested_floor": 12}
            )
            async with DbConnectionPool.acquire() as conn:
                new_rows = await conn.fetch(
                    "SELECT action_type, target_id, event_payload::text AS p FROM audit_log_chain "
                    "WHERE log_index > $1 ORDER BY log_index",
                    before,
                )
            print(
                "BUG-39 actual:", dest.status_code, dest.json().get("reason_code"),
                "new audit rows:", [(r["action_type"], r["target_id"]) for r in new_rows],
            )
            assert dest.status_code == 409
            assert dest.json().get("reason_code") == DenialReason.COMMAND_CONFLICT_REJECTED
            assert any(
                "COMMAND_CONFLICT" in r["p"] or "REJECT" in r["action_type"] for r in new_rows
            ), "rejected destination command left no audit row"

    asyncio.run(scenario())
