# Deploying and Spotify sign-in

## The hosted version

`infrastructure/app.Dockerfile` builds one container that runs the whole app. FastAPI listens on the public `$PORT` and serves `/api` and `/ws` itself. It passes every other request to the Next.js server on a private port. The web app calls the API on the same origin, so there's no CORS setup or second URL to configure. `infrastructure/start.sh` starts both processes.

[`render.yaml`](../render.yaml) is a Render blueprint for one free web service.

1. Open `https://render.com/deploy?repo=https://github.com/yesjermo/somewhere-fm` while signed in to Render, or go to **New → Blueprint** and pick this repo.
2. Leave `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` empty for now. The site works without them, and the Spotify page says sign-in is switched off.
3. Deploy. The first build takes several minutes. You'll get an address like `https://somewhere-fm.onrender.com`. If that name is taken, Render adds a suffix.

The free plan has limits you should know about:
- **It sleeps.** After about 15 idle minutes, the next visit takes up to a minute to wake it.
- **Its disk is temporary.** Accounts, postcards and wrapped cards made on the live site disappear on every restart or redeploy. The simulated demo world is rebuilt at build time, so it's always there. To keep real accounts, set `DATABASE_URL` to a hosted Postgres database (install extra: `postgres`).
- **Midnight Radio presence** stays in memory unless `REDIS_URL` is set.

The app's own rules still apply on the live site. Every listener in the demo is simulated, and signing in never makes anyone discoverable until they opt in.

## Spotify sign-in

The app uses Spotify's Authorization Code flow with PKCE and asks for two read-only scopes: `user-top-read` and `user-read-recently-played`. On sign-in it reads your top artists (long, medium and short term), your top songs, and your last 50 plays. It imports them and throws the access token away. It never stores a Spotify login, posts anything, reads email, or touches audio.

New accounts made through Spotify start **private**, with the alias "listener", never the Spotify display name. The settings page asks people to finish their profile and opt in to discovery. People must confirm they're 18 or older before signing in.

### Set it up

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) and create an app. Choose **Web API**.
2. Under **Redirect URIs**, add each address you'll use:
   - live site: `https://<your-render-address>/api/v1/spotify/callback`
   - local development: `http://127.0.0.1:8000/api/v1/spotify/callback`. Spotify only accepts plain `http` on loopback IPs, not `localhost`.
3. Copy the **Client ID**. The client secret is optional, because PKCE works without it. If you use it, keep it out of git.
4. **Live site:** in Render go to the service → **Environment**, set `SPOTIFY_CLIENT_ID` (and optionally `SPOTIFY_CLIENT_SECRET`), and save. Render redeploys. The redirect URI comes from `RENDER_EXTERNAL_URL` automatically. Set `SPOTIFY_REDIRECT_URI` only if you use a custom domain.
5. **Locally:** export `SPOTIFY_CLIENT_ID=...` before starting the API, and open the web app at `http://localhost:3000`.

### Who can sign in

A new Spotify app starts in **development mode**. Only Spotify accounts you add under **User Management** in the dashboard can sign in, and Spotify caps how many you can add. Everyone else gets an error from Spotify. To open sign-in to anyone, request an extended quota from Spotify, which reviews the app first. Check Spotify's current developer terms before applying, especially the parts about matching people and storing data.

### Endpoints

| route | does |
| --- | --- |
| `GET /api/v1/spotify/status` | `{configured, connected}` |
| `POST /api/v1/spotify/start` | returns the Spotify authorize URL; `{adult_confirmed: true}` is required for new accounts |
| `GET /api/v1/spotify/callback` | Spotify returns here; imports taste and redirects to `/connect/spotify` on the web app |
| `POST /api/v1/spotify/claim` | trades the one-time code from that redirect for the device token |

Pending sign-ins and one-time codes live in memory, so sign-in assumes a single API process. Tests run the whole flow against a fake Spotify (`apps/api/tests/test_api.py`, the `spotify` tests).
