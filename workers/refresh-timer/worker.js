// irelandnow-refresh-timer: starts the site's refresh on time.
//
// GitHub runs scheduled workflows on a best-effort basis: on busy days the "every 15 minutes"
// schedule in .github/workflows/refresh.yml arrives late or only about once an hour. A Cloudflare
// cron trigger is punctual, so this Worker asks GitHub to start the refresh every 15 minutes
// (cron "7,22,37,52 * * * *", set in the Worker's settings) and GitHub's own schedule becomes
// a fallback. Runs share one concurrency group, so an overlap just queues; nothing runs twice at once.
//
// Secret (Worker settings, never in this repo): GITHUB_TOKEN, a fine-grained personal access token
// for Ralphg85ni/ireland-now only, with Repository permissions > Actions: Read and write.
// No public endpoint: any web request gets a 404.

const DISPATCH = "https://api.github.com/repos/Ralphg85ni/ireland-now/actions/workflows/refresh.yml/dispatches";

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(start(env, event.cron));
  },
  async fetch() {
    return new Response("Not found", { status: 404 });
  },
};

async function start(env, cron) {
  if (!env.GITHUB_TOKEN) {
    console.error("GITHUB_TOKEN secret is not set");
    return;
  }
  const r = await fetch(DISPATCH, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "irelandnow-refresh-timer",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (r.status === 204) {
    console.log(`refresh started (${cron})`);
  } else {
    // 401: token expired or wrong. 403/404: token lacks Actions write on this repo.
    console.error(`refresh not started: HTTP ${r.status} ${(await r.text()).slice(0, 300)}`);
  }
}
