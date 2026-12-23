# Refresh timer (Cloudflare Worker)

Starts the 15-minute refresh on time, because GitHub's own schedule runs late on busy days.
Free on Cloudflare's Workers plan (a cron trigger and four small requests an hour).

## One-off setup

1. **GitHub token.** github.com → Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token.
   - Name: `irelandnow-refresh-timer`. Expiration: one year (a reminder to renew it is worth setting).
   - Repository access: Only select repositories → `ireland-now`.
   - Permissions → Repository permissions → **Actions: Read and write**. Nothing else.
   - Copy the token (it's shown once).
2. **Worker.** Cloudflare dashboard → Workers & Pages → Create → Create Worker → name it
   `irelandnow-refresh-timer` → Deploy → Edit code → replace everything with `worker.js` → Deploy.
3. **Secret.** The Worker → Settings → Variables and Secrets → Add → Type: Secret,
   name `GITHUB_TOKEN`, value: the token → Deploy.
4. **Schedule.** The Worker → Settings → Trigger events → Add → Cron triggers →
   `7,22,37,52 * * * *` → Add.
5. Optional: Settings → Domains & Routes → turn off the workers.dev address (the Worker has no web page).

## Checking it

The Worker's Logs (Observability) show `refresh started` every 15 minutes. On GitHub, refresh runs
started this way show as "workflow_dispatch". If the log shows `HTTP 401`, the token has expired:
make a new one and replace the secret.
