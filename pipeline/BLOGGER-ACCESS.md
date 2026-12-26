# Blogger access — what works, what does not, and the durable fix

Blog: https://sh8lna.blogspot.com/ · blog ID `6803684544286297276` · owner zayed9540@gmail.com

## What is set up

- **Blogger API v3** is enabled on Google Cloud project **979242157073** — *not* on `sh8lna-blogger` (`project-bbcaa046-3994-486c-9e4`). That second project was created by mistake; the OAuth client actually lives in 979242157073, and the API must be enabled there.
- **OAuth client** type Desktop app, name `sh8lna blogger`, redirect `http://localhost:8765`, scope `https://www.googleapis.com/auth/blogger`.
- Publishing through the API **works**: a real post was created this way (`/2026/12/blogger-api-api-test-post.html`). Slugs come from the Latin words in the title.

## The constraint that matters

**The vault is write-only.** `tools vault create` / `update` store a secret and never return it, and `tools vault fill` only types it into a browser field. So:

- An agent **cannot** read a stored refresh token back to mint access tokens from a script.
- The item `Blogger API — شغلنا refresh token` (username = client ID, password = refresh token) is therefore useful only for a human or a vault-fill flow, **not** for automated publishing.

### The durable fix (do this once)

Whichever agent completes an OAuth consent must, **before** saving anything to the vault:

1. Write the refresh token to a file it can read, e.g. `/downloads/blogger_refresh_token.txt`, plus a one-line README naming the client ID it belongs to.
2. Hand that file to the agent that will publish, as a **message attachment** (attachments land in the receiving agent's own private filesystem). Never put the token in a message body.
3. Save a copy in the vault as a backup for humans, then delete the working copy when the receiving agent has it.

Note: `tools vault create --password-path FILE` **deletes FILE** after reading it. Do not use it on the only copy of a token you still need.

## Consent flow (when a new token is needed)

1. Open (in a cloud-browser session signed in as the owner):
   `https://accounts.google.com/o/oauth2/v2/auth?client_id=<CLIENT_ID>&redirect_uri=http%3A%2F%2Flocalhost%3A8765&response_type=code&scope=https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fblogger&access_type=offline&prompt=consent&login_hint=zayed9540%40gmail.com`
2. Google may ask for **device confirmation**: the owner approves on his phone and types **the number shown in the browser**. The number must match the screen exactly; if the phone shows a different number the prompt belongs to an older attempt and will not complete this page.
3. Click `متابعة` on the consent screen. The browser then fails to load `http://localhost:8765/?code=...` — that is expected. Read the code from the failed navigation:
   `performance.getEntriesByType("navigation")[0].name` → the `code=` parameter.
4. Exchange the code at `https://oauth2.googleapis.com/token` (grant_type=authorization_code, redirect_uri=http://localhost:8765) to get the refresh token.

## The alternative that avoids tokens per agent

A GitHub Actions workflow in this repo can publish with a **repo secret** (`BLOGGER_REFRESH_TOKEN`) instead of giving any agent the token:

1. Add the refresh token as a repo secret (Settings → Secrets → Actions).
2. A workflow (`.github/workflows/blog-publish.yml`) exchanges the secret for an access token and POSTs to the Blogger API.
3. The agent only writes the article HTML into the repo (e.g. `blog/queue/*.md`); the workflow publishes it.

That keeps the secret in one place the agent never reads, and makes the daily 6-posts routine independent of browser sessions and phone approvals.

## Open items (as of 2026-12-26)

- **Test post still live** — delete post id `4868094377968327969` (`/2026/12/blogger-api-api-test-post.html`). Either through the Blogger posts list UI or `DELETE https://www.googleapis.com/blogger/v3/blogs/6803684544286297276/posts/4868094377968327969`.
- **The 6 original posts have no link to the jobs pages.** Add one relevant link each through the API (`PATCH .../posts/<id>` with `{"content": ...}`). The web editor cannot do it: it escapes pasted HTML and keeps an internal model, so DOM edits do not save.
- **Search Console indexing requests** for the 6 post URLs were not made.
