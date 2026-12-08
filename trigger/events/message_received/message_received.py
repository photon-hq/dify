import re
from collections.abc import Mapping
from typing import Any

from dify_plugin.entities.trigger import Variables
from dify_plugin.errors.trigger import EventIgnoreError
from dify_plugin.interfaces.trigger import Event
from werkzeug import Request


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


def addressed(message: Mapping[str, Any]) -> bool:
    """Whether the message is addressed to the agent that received it: it is in a direct space
    (or one without a kind), its platform does not report mentions, or it mentions the agent."""
    if ((message.get("space") or {}).get("kind") or "direct") == "direct":
        return True
    mentioned = mentioned_ids(message.get("content") or {})
    return mentioned is None or (message.get("receivedBy") or {}).get("id") in mentioned


class MessageReceivedEvent(Event):
    """Photon's received message, as the delivery carries it, becomes the workflow's variables."""

    def _on_event(
        self, request: Request, parameters: Mapping[str, Any], payload: Mapping[str, Any]
    ) -> Variables:
        message = payload["data"]["object"]
        platforms = parameters.get("platforms") or []
        if platforms and message.get("platform") not in platforms:
            raise EventIgnoreError(f"Platform {message.get('platform')} is not selected.")
        if parameters.get("mentioned_only") in (True, "true") and not addressed(message):
            raise EventIgnoreError("The message does not mention the agent that received it.")
        text = (message.get("content") or {}).get("text") or ""
        contains = parameters.get("text_contains")
        if contains and contains.lower() not in text.lower():
            raise EventIgnoreError(f"Text does not contain: {contains}")
        pattern = parameters.get("text_regex")
        if pattern:
            try:
                matched = re.search(pattern, text)
            except re.error as error:
                raise EventIgnoreError(f"Invalid text regex: {error}") from None
            if not matched:
                raise EventIgnoreError(f"Text does not match regex: {pattern}")
        return Variables(variables=message)
