"""Photon's message.received deliveries, answered by the Dify chat app the endpoint selects."""

import base64
import hashlib
import hmac
import json
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from dify_plugin import Endpoint
from photon_api import Photon
from photon_api.rpc_generated import SendMessageInput
from werkzeug import Request, Response

ORIGIN = "https://api.photon.codes"
TOLERANCE_SECONDS = 300


def verify_signature(request: Request, secret: str, now: float) -> None:
    """Check a delivery's Standard Webhooks signature and timestamp, as Photon signs them."""
    key = base64.b64decode(secret.removeprefix("whsec_"))
    if not key:
        raise ValueError("The endpoint has no signing secret yet.")
    webhook_id = request.headers.get("webhook-id", "")
    timestamp = request.headers.get("webhook-timestamp", "")
    signatures = request.headers.get("webhook-signature", "").split()
    if not webhook_id or not re.fullmatch(r"[0-9]+", timestamp) or not signatures:
        raise ValueError("Missing or malformed Photon webhook headers.")
    if abs(now - int(timestamp)) > TOLERANCE_SECONDS:
        raise ValueError("The Photon webhook timestamp is more than 5 minutes off.")
    signed = f"{webhook_id}.{timestamp}.".encode() + request.get_data()
    expected = b"v1," + base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest())
    if not any(hmac.compare_digest(signature.encode(), expected) for signature in signatures):
        raise ValueError("Invalid Photon webhook signature.")


def mentioned_ids(content: Mapping[str, Any]) -> set[str] | None:
    """The user IDs a message's content mentions, from the content and its parts, or None when it
    has no mentions list, which means its platform does not report mentions.

    Entries may be user IDs or objects with a string id; anything else is ignored.
    """
    lists = [
        part["mentions"]
        for part in [content, *(content.get("parts") or [])]
        if isinstance(part, Mapping) and isinstance(part.get("mentions"), list)
    ]
    if not lists:
        return None
    return {
        entry if isinstance(entry, str) else entry["id"]
        for mentions in lists
        for entry in mentions
        if isinstance(entry, str)
        or (isinstance(entry, Mapping) and isinstance(entry.get("id"), str))
    }


@dataclass(frozen=True)
class Reply:
    """How to answer a message: its conversation, which keys the app conversation, and the parent
    the reply is sent under."""

    conversation: str
    parent_id: str | None = None


def plan_reply(message: Mapping[str, Any], respond_to: str | None) -> Reply | None:
    """Decide whether the endpoint answers a received message, and how; None skips it.

    A human's text message to an agent is answered unless respond_to is "mentions" (the default)
    and the message is in a group space of a platform that reports mentions, without mentioning
    the agent. On Slack, each thread is its own conversation and the reply goes into the thread;
    top-level direct messages are not threaded.
    """
    if (
        message["content"]["type"] != "text"
        or message["sentBy"]["kind"] == "agent"
        or "receivedBy" not in message
    ):
        return None
    space = message.get("space") or {}
    direct = (space.get("kind") or "direct") == "direct"
    if respond_to != "all" and not direct:
        mentioned = mentioned_ids(message["content"])
        if mentioned is not None and message["receivedBy"]["id"] not in mentioned:
            return None
    if message.get("platform") == "slack":
        # A top-level direct message stays flat; any other message is answered in its thread.
        root = message.get("parentMessageId") or (None if direct else message["id"])
        if root:
            return Reply(f"{space['id']}:{root}", root)
    return Reply(space["id"])


def send_reply(
    settings: Mapping, project_id: str, message: dict[str, Any], text: str, parent_id: str | None
) -> None:
    """Send text into the message's space from the agent user that received it, under parent_id
    when it is set."""
    photon = Photon(
        base_url=ORIGIN,
        headers={"Authorization": f"Bearer {settings['api_key']}"},
    )
    body: dict[str, Any] = {
        "spaceId": message["space"]["id"],
        "senderId": message["receivedBy"]["id"],
        "content": {"type": "text", "format": "plain", "text": text},
    }
    if parent_id:
        body["parentMessageId"] = parent_id
    photon.projects.send_message(
        SendMessageInput.model_validate(
            {
                "path": {"id": project_id},
                "headers": {"Idempotency-Key": f"{message['id']}.reply"},
                "body": body,
            }
        )
    )


class PhotonBotEndpoint(Endpoint):
    """Answer received text messages in their space, with one app conversation per space, or per
    thread on Slack."""

    def _invoke(self, r: Request, values: Mapping, settings: Mapping) -> Response:
        try:
            verify_signature(r, settings.get("signing_secret") or "", time.time())
        except ValueError as error:
            return Response(str(error), status=401)
        delivery = json.loads(r.get_data())
        if delivery["type"] != "message.received":
            return Response(status=200)
        message = delivery["data"]["object"]
        reply = plan_reply(message, settings.get("respond_to"))
        if reply is None:
            return Response(status=200)
        app = settings["app"]
        key = f"{app['app_id']}:{reply.conversation}"
        storage = self.session.storage
        state = json.loads(storage.get(key)) if storage.exist(key) else {}
        # Photon delivers a message again after a timeout or an error; answer it only once.
        if state.get("message_id") == message["id"]:
            return Response(status=200)
        state["message_id"] = message["id"]
        storage.set(key, json.dumps(state).encode())
        result = self.session.app.chat.invoke(
            app_id=app["app_id"],
            query=message["content"]["text"],
            inputs=app.get("inputs", {}),
            response_mode="blocking",
            conversation_id=state.get("conversation_id"),
        )
        if result["conversation_id"] != state.get("conversation_id"):
            # Photon may deliver the space's next message while a slow call runs, so the record is
            # read again instead of writing back this message's copy.
            current = json.loads(storage.get(key))
            current["conversation_id"] = result["conversation_id"]
            storage.set(key, json.dumps(current).encode())
        if result["answer"]:
            send_reply(
                settings, delivery["data"]["projectId"], message, result["answer"], reply.parent_id
            )
        return Response(status=200)
