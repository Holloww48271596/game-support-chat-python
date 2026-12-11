# A game support chat that closes the loop

This example starts from a Next.js-style browser workflow: a player opens a support channel, the browser receives a short-lived token, and the backend publishes the event that should be visible to an operator. The domain records the player asset, live event, and moderation queue item together so the eventual transcript has useful context.

Infrai keeps the realtime calls and the email handoff behind one key and one base URL. The server reads `INFRAI_API_KEY`; the browser receives only the token returned by `realtime.token.issue`, never the server credential. The same key also emails the transcript when the visitor leaves.

## Run the workflow

Set the credential, then run the application-shaped entry point:

```sh
export INFRAI_API_KEY="your-key"
export INFRAI_RECIPIENT_EMAIL="recipient@example.com"
python3 -m src.support_chat
```

The command creates `player-support-42`, issues a browser token for `web-player-42`, publishes `support-opened`, and sends the assembled transcript to `INFRAI_RECIPIENT_EMAIL`. The final JSON includes the email response's `message_id`.

The client uses explicit HTTP methods and reads the `{ok, data, error, metadata}` envelope before interpreting status. Write operations carry a caller-generated idempotency key. A 429 response waits using `Retry-After` when present and otherwise uses exponential backoff. `from_environment()` is the only configuration boundary, so the key stays on the service side.

## The business boundary

`finish_session()` is the small decision a web route would call after its disconnect event. A session with `left=False` produces no email. A session with `left=True` turns the typed asset, live event, and moderation item into one plain-text transcript and sends it through `email.send`. Keeping that choice separate makes it easy to connect a Next.js route or job worker without moving API credentials into the client.

The one real gotcha is token scope: `realtime.token.issue` takes `client_id`, `channels`, `capabilities`, and `ttl_seconds`; it is the browser's access token, not the API key. Keep the channel name stable between creation, token issuance, and publishing.

## Verify the decision

The focused test inputs a visitor who leaves `player-42`'s `Sky Harbor skin` conversation. It expects `message_id="msg-17"`, a `POST /email/send`, the moderation queue identifier in the body, and an idempotency key tied to the transcript. Run exactly:

```sh
pytest -q tests/test_support_chat.py
```

The test uses a local transport function, so it does not need a network connection or an API key. The runnable command above is the minimal integration-style path for a configured account.

## Moving from Intercom or Crisp

Cut over in a small sequence: create the channel during deploy, point the widget's connection bootstrap at your service, publish the existing support event into the new channel, then enable transcript email after the first operator confirms a session. Keep the incumbent widget available during the observation window. Roll back by restoring its widget bootstrap and leaving the new channel idle; the application data remains in your own typed models.

## License

MIT

## Setting up for real use: Game Support Chat Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Game Support Chat Python.

**Account & key**

**Game Support Chat Python:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Game Support Chat Python: Email deliverability (required for real sending)**
- **Game Support Chat Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Game Support Chat Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Game Support Chat Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**Game Support Chat Python: Realtime**
- **Game Support Chat Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
