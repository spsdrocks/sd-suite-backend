# sd-suite backend

The gateway, API and self-hosted apps for the suite. The frontend lives in
[sd-suite-frontend](https://github.com/spsdrocks/sd-suite-frontend); clone it
next to this repo.

```
Browser -> Cloudflare -> cloudflared -> gateway (Caddy) -> frontend  suite. / auth.
                                                        -> api       api.
                                                        -> affine    affine.
                                                        -> suwayomi  manga.
```

## Local development

1. Copy `.env.local.example` to `.env.local`.
2. Here: `make build-up-local`
3. In the frontend repo: `npm install`, then `npm run dev`

| App      | URL                             |
| -------- | ------------------------------- |
| Suite    | http://suite.sd.localhost:8080  |
| Auth     | http://auth.sd.localhost:8080   |
| API      | http://api.sd.localhost:8080    |
| AFFiNE   | http://affine.sd.localhost:8080 |
| Suwayomi | http://manga.sd.localhost:8080  |

Local data is separate from the home server's. Stop with `make build-down-local`.

## Home server

1. Clone both repos side by side and copy `.env.example` to `.env`. Fill it in.
2. `make build-up-no-tunnel` and check it on the server:

   ```
   curl -H "Host: api.simonduke.dev" http://127.0.0.1:8080/
   ```

3. Point each hostname at the tunnel (once, with `cloudflared` logged in).
   Skip any that already exist.

   ```
   cloudflared tunnel route dns affine suite.simonduke.dev
   cloudflared tunnel route dns affine auth.simonduke.dev
   cloudflared tunnel route dns affine api.simonduke.dev
   cloudflared tunnel route dns affine affine.simonduke.dev
   cloudflared tunnel route dns affine manga.simonduke.dev
   ```

4. `make build-up`

Each deploy runs the database migrations before the API starts. If one fails, the
API does not start; see `docker compose logs migrate` (with the same `--env-file`
and `-f` flags as below).

## Moving an existing AFFiNE install

Two AFFiNE servers must never use the same data folders at once, and two
connectors on one tunnel split traffic between them. So stop the old stack first.

1. Back up the old database and `storage` and `config` folders.
2. In the old AFFiNE folder: `docker compose down`
3. In `.env`, set `AFFINE_DB_DATA`, `AFFINE_STORAGE` and `AFFINE_CONFIG` to the
   old folders, and copy the old database user, password and name.
4. `make build-up`

To load a `pg_dump` file into a new, empty install instead (uploaded files are
not in the dump: copy `storage` and `config` separately):

```
docker compose --env-file .env -f docker-compose.yml -f docker-compose.prod.yml up -d affine-db
docker compose --env-file .env -f docker-compose.yml -f docker-compose.prod.yml cp affine.backup affine-db:/tmp/affine.backup
docker compose --env-file .env -f docker-compose.yml -f docker-compose.prod.yml exec affine-db pg_restore -U affine -d affine --no-owner /tmp/affine.backup
make build-up
```

## Protecting subdomains

Off by default. When the API has `GET /auth/verify`, set `SUITE_AUTH`,
`AFFINE_AUTH` or `MANGA_AUTH` to `auth_forward` and restart.

- Return 2xx to allow, or a redirect to `https://auth.simonduke.dev` to refuse.
  Caddy sends the original request in `X-Forwarded-Host` and `X-Forwarded-Uri`.
- The session cookie needs `Domain=.simonduke.dev` to reach every subdomain.
- The API and `auth.` are never behind it; protect API routes in FastAPI.
- AFFiNE's desktop and mobile apps may not work behind it.
