# Photon for Dify

Send and read messages on iMessage, SMS, WhatsApp, WhatsApp Business, email, and Telegram from Dify workflows, chatflows, and agents, through [Photon](https://photon.codes/?utm_source=dify&utm_medium=integration&utm_campaign=readme)'s messaging API ([API reference](https://photon.codes/docs/beta/api-reference?utm_source=dify&utm_medium=integration&utm_campaign=readme)).

Photon calls a conversation a *space*. Each space belongs to one platform (`imessage`, `sms`, `whatsapp`, `whatsapp_business`, `email`, or `telegram`), and a message sent into a space goes out on that platform, so the same tools work for every channel.

## Tools

| Tool | What it does | Photon API |
|---|---|---|
| `send_message` | Sends text (`type: text`) or JPEG, PNG, GIF, or WebP images of up to 10 MB each (`type: attachment`) into an existing space. | [Upload attachment](https://photon.codes/docs/beta/api-reference/attachments/upload-attachment?utm_source=dify&utm_medium=integration&utm_campaign=readme), [Send a Message](https://photon.codes/docs/beta/api-reference/messages/send-a-message?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `list_spaces` | Lists spaces, optionally for one platform or participant. | [List Spaces](https://photon.codes/docs/beta/api-reference/spaces/list-spaces?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `create_or_get_space` | Returns the space for the given users on one platform, creating it if needed. | [Create or get a Space](https://photon.codes/docs/beta/api-reference/spaces/create-or-get-a-space?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `list_messages` | Lists messages by platform, direction, and creation time, or one space's messages. | [List Messages](https://photon.codes/docs/beta/api-reference/messages/list-messages?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `get_message` | Returns one message with its sender, content, and delivery status. | [Get a Message](https://photon.codes/docs/beta/api-reference/messages/get-a-message?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `get_user` | Returns one user's handle, and whether it is an agent (a line or account Photon manages) or a person. | [Get an User](https://photon.codes/docs/beta/api-reference/users/get-an-user?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `create_or_get_user` | Returns the user for a phone number or email address on one platform, creating it if Photon does not know it yet. | [Create or get a User](https://photon.codes/docs/beta/api-reference/users/create-or-get-a-user?utm_source=dify&utm_medium=integration&utm_campaign=readme) |
| `get_attachment` | Returns an attachment's metadata, and its file as a Dify file. | [Get attachment](https://photon.codes/docs/beta/api-reference/attachments/get-attachment?utm_source=dify&utm_medium=integration&utm_campaign=readme), [Download attachment](https://photon.codes/docs/beta/api-reference/attachments/download-attachment?utm_source=dify&utm_medium=integration&utm_campaign=readme) |

## Setup

1. In your Photon project, connect the channels you will use ([Messaging](https://photon.codes/docs/beta/messaging?utm_source=dify&utm_medium=integration&utm_campaign=readme)). The plugin does not connect channels.
2. Create an Account Service Key (`pho_ask_`) or a Project API key (`pho_sk_`), and copy the project ID (`pho_prj_`) ([Set up your project](https://photon.codes/docs/beta/get-started/project?utm_source=dify&utm_medium=integration&utm_campaign=readme)).
3. Install **Photon** from the Dify Marketplace, then authorize it under **Tools > Photon**:

| Credential | Required | Value |
|---|---|---|
| `api_key` | Yes | The raw key, without `Bearer`. |
| `project_id` | Yes | The project ID. |

On self-hosted Dify, set `INTERNAL_FILES_URL` (or `FILES_URL`) to a Dify API address the plugin can reach; otherwise the plugin cannot download the images it is asked to send.

## Usage

Send text, or images with optional text:

```json
{
  "space_id": "pho_spc_…",
  "sender_id": "pho_usr_…",
  "type": "attachment",
  "format": "plain",
  "attachments": ["<image files from a Dify file variable>"],
  "text": "Your order has shipped.",
  "idempotency_key": "order-1042-photos-v1"
}
```

- Several images, or images with text, are sent as one `group` message: the text first, then the images in order. Each image is uploaded to Photon before the message.
- `sender_id` is the project's agent user in the space: the `receivedBy.id` of a message received in it, or the `sentBy.id` of one sent from it. `get_user` tells agents (`kind: agent`) from people; this project's dedicated lines have `details.resourceId`.
- `parent_message_id` (reply) and `email_subject` are optional.
- `type` and `format` are required and have no default. `format` is `plain`, which sends the text as written, or `markdown`, which is CommonMark with GFM tables and strikethrough. Photon renders Markdown with the channel's own formatting where the channel has it, for example on Telegram, and as readable plain text elsewhere; it rejects HTML in Markdown.
- Photon decides what each channel accepts. When it rejects a send, the error keeps Photon's status, code and reason, for example `Photon API HTTP 422 (UNSUPPORTED_CONTENT): …`. Photon's [problem catalog](https://photon.codes/docs/beta/problems/catalog?utm_source=dify&utm_medium=integration&utm_campaign=readme) lists the codes.
- Sending is asynchronous: the result is usually `dispatched`. Call `get_message` later: `delivered` confirms delivery, `accepted` means the channel took the message without confirming delivery (`acceptance.code` says why), and `failed` carries `failure` (`failure.code` and `failure.detail` say why).
- Reuse the same `idempotency_key` to retry a send safely. If you omit it, the plugin generates one and returns it in the result, and in the error if the send fails.

To start a conversation with someone new, get their user with `create_or_get_user`, then a space with `create_or_get_space`, and send into that space:

```json
{"platform": "sms", "handle": "+14155550123"}
{"platform": "sms", "participant_ids": "pho_usr_<agent>,pho_usr_<person>"}
```

- `participant_ids` must include one of the project's agents, the one that will send: the `receivedBy.id` of a message received on that line, or the user `create_or_get_user` returns for the line's own number (`kind: agent`). Their order does not matter: when several of the project's lines are participants, Photon uses the one created first. A new iMessage space needs one of the project's dedicated lines; a shared line only returns the existing direct space with a person assigned to the project on that line.
- A known handle returns its existing user, and direct spaces and SMS groups with the same participants return the existing space. On email, each new `idempotency_key` starts a new thread.
- Photon can accept a new space and create it in the background. The tool then fails with a message that says so; check `list_spaces` shortly (or subscribe to Photon's `space.created` webhook) to find the space, since repeating the same `idempotency_key` keeps returning accepted.

Lists return Photon's page: `items`, and `nextPageToken` when there are more. To get the next page, pass it as `page_token` with the same filters. `page_size` defaults to 20 and goes up to 100 for `list_spaces` and 200 for `list_messages`; a larger value is sent as that limit. To list one space's messages, pass `space_id` with `perspective_user_id`, the project's agent user in that space; Photon then does not accept `platform`, `created_since` or `created_before`.

Results are Photon's objects as the API returns them. A message has `id`, `platform`, `space`, `sentBy`, `receivedBy` when Photon records it, `content`, `parentMessageId`, `status`, `timestamps`, `deletedAt`, which is set when the message was deleted (`list_messages` includes deleted messages), and `acceptance` or `failure` when they apply; a text message's text is `content.text`. Each top-level field of a result is also a named output variable.

`get_attachment` returns the file as a Dify file output for workflows, for example for a vision model; in Agent apps the model cannot see the file. Files over 50 MB, Dify's default limit for plugin files, are not downloaded.

## Connection requirements

The plugin makes HTTPS requests to Photon at `api.photon.codes`, and downloads the images to send from the URLs Dify provides for them.

## Limitations

- Received messages start workflows through the separate Photon Trigger plugin, in `trigger/` of this repository. Delivery status webhooks are not covered.
- Photon does not create users or spaces on Telegram (`OPERATION_UNAVAILABLE`); a Telegram conversation starts when the person messages the bot.
- Sending covers text and images. Reading returns every content type.
- Classic Agent apps cannot pass files to tools, so they send text only; workflows and the newer Agent can send images.

## Privacy

See [PRIVACY.md](PRIVACY.md).

## Development

Source: [photon-hq/dify](https://github.com/photon-hq/dify). With Python 3.12:

```sh
pip install -r requirements.txt ruff==0.15.0
ruff check .
ruff format --check .
python -m unittest discover -s tests
```

The tests mock Photon and Dify's file downloads and never send messages.

Every merge to `main` publishes a GitHub prerelease with a staging build and the production candidate. The production release is published by running the **Promote to production** workflow.

## License

[Apache-2.0](LICENSE)
