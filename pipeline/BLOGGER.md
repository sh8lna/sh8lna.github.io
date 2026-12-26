# Publishing to شغلنا's blog from the API

Blog: https://sh8lna.blogspot.com/ — blog ID `6803684544286297276`, owned by zayed9540@gmail.com.
Blogger API v3 is enabled on Google Cloud project **979242157073** (the same project that owns the OAuth client).

## Credentials (vault, never in the repo)

| Vault item | Holds |
| --- | --- |
| `Blogger API — شغلنا` | username = OAuth **client ID**, password = **client secret** |
| `Blogger API — شغلنا refresh token` | username = client ID, password = **refresh token** (scope `https://www.googleapis.com/auth/blogger`) |

Client type: Desktop app, redirect URI `http://localhost:8765`. The consent flow must be completed in a browser signed in as the blog owner; Google asks for device confirmation on the owner's phone, so the user has to approve it.

## Get an access token

```bash
curl -s -X POST https://oauth2.googleapis.com/token \
  -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET" \
  -d refresh_token="$REFRESH_TOKEN" -d grant_type=refresh_token
```

## Publish a post

```bash
curl -s -X POST "https://www.googleapis.com/blogger/v3/blogs/6803684544286297276/posts/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "Content-Type: application/json" \
  -d '{"kind":"blogger#post","title":"العنوان بالعربي (english words for slug)","content":"<p>...</p>","labels":["التصنيف"]}'
```

The response carries the post `id` and `url`. Posts are live immediately (`status: LIVE`).

## Slugs

The URL slug is built from the **Latin words in the title**. An all-Arabic title produces `blog-post_725`-style URLs; including a few English words (e.g. `(api test post)`) yields a readable slug like `/2026/12/blogger-api-api-test-post.html`.
Slugs cannot be changed after publishing without republishing under a new URL, so put the Latin words in the title when the post is first created.

## Known limits

- The blog's Search Console property is verified and its sitemap reads successfully (5-6 pages discovered), but the indexing report was still processing on 2026-12-26.
- The web editor escapes pasted HTML and keeps its own internal model, so editing existing posts programmatically through the page does not save. Use the API.
