# Grant API

Tiny proxy around Garena's **OAuth guest token:grant** endpoint.

The bulk launcher calls this API instead of hitting Garena directly. Deploy
multiple instances on different regions/IPs and rotate between them to spread
outbound login traffic and avoid `429 too_many_requests`.

## Endpoint

```
GET /api/grant?API_KEY=<key>&uid=<uid>&password=<password>
```

Response is Garena's raw JSON (unchanged):

```json
{
  "code": 0,
  "data": {
    "uid": 8504859940,
    "access_token": "...",
    "refresh_token": "...",
    "expires_in": 1296000,
    "...": "..."
  }
}
```

Errors:

| status | code  | meaning                         |
|--------|-------|---------------------------------|
| 403    | 1001  | invalid API_KEY                 |
| 400    | 1002  | uid/password missing            |
| 429    | 429   | upstream rate limited           |
| 502    | 1003  | upstream network error          |
| 502    | 1004  | upstream returned non-JSON      |
| 500    | 2000  | server misconfigured            |

Health: `GET /api/health` → `{"ok": true}`

## Deploy on Vercel

1. Push this repo to GitHub.
2. Import it in Vercel.
3. Project → Settings → **Environment Variables**:

   | Name                | Value                                    |
   |---------------------|------------------------------------------|
   | `GRANT_API_KEY`     | a long random string (e.g. `openssl rand -hex 32`) |
   | `GRANT_RATE_PER_SEC`| `2` (optional)                           |
   | `GRANT_PROXY`       | outbound proxy URL (optional)            |

4. Deploy.
5. Test:

   ```bash
   curl "https://<your-app>.vercel.app/api/grant?API_KEY=<key>&uid=8504859940&password=<hash>"
   ```

### Multiple IPs

Deploy **one Vercel project per IP/proxy** (or one per region), each with its
own `GRANT_PROXY`. Point different domains (e.g. `api1.example.com`,
`api2.example.com`) at each deployment, then rotate them in the launcher.

## Run locally

```bash
cp .env.example .env
# edit .env → set GRANT_API_KEY

pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)   # bash/zsh
python app.py
# → http://127.0.0.1:8000/api/grant?API_KEY=...&uid=...&password=...
```

## Rate limiting

Each instance self-limits outbound requests to `GRANT_RATE_PER_SEC`
(default `2/sec`). With 10 instances you get ~20 req/sec against Garena.
Lower it if you still see `429`.