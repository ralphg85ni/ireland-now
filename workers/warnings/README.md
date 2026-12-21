# Warnings API (Cloudflare Worker)

`worker.js` serves `https://api.irelandnow.org/warnings` for the Warnings now page. It reads Met Éireann's
and the Met Office's warning feeds at most once a minute, so the page stays within the Met Office
licence's near-real-time rule (on average under 5 minutes behind, never more than 10), which the
15-minute site refresh can't meet.

Free plan: 100,000 requests a day, no card needed. Each page view makes one request, and answers are
cached for 60 seconds, so the feeds are read about once a minute at most.

## Set up (done 21 Dec 2026: Worker `irelandnow-api`, custom domain api.irelandnow.org)

1. Cloudflare dashboard → **Workers & Pages** → **Create** → **Create Worker**. Name it `irelandnow-api`
   and press **Deploy** (it deploys a "Hello World" first).
2. **Edit code**, replace everything with the contents of `worker.js`, and press **Deploy**.
3. Worker → **Settings** → **Domains & Routes** → **Add** → **Custom domain** → `api.irelandnow.org` → **Add domain**.
   Cloudflare creates the DNS record and certificate itself. The main site's DNS records stay as they are
   (DNS only, served by GitHub Pages).
4. Open `https://api.irelandnow.org/warnings`: it should show JSON with `"sources"` for both services.

## Updating

Paste the new `worker.js` into the Worker's code editor and deploy. The page lives in `tiles/warnings-now/`.

## Behaviour

- Each source is fetched with an 8-second timeout. If one fails, its last good copy is used for up to
  7 minutes (marked `stale`), then it's reported as unavailable and the page links to that service.
- Only `GET /warnings` is answered; CORS allows irelandnow.org.
- Met Office text is passed through unaltered; Met Éireann's description HTML is passed through and the
  page shows its text, paragraphs and list items, without other markup.
