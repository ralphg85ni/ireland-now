// irelandnow-refresh-timer: starts the site's refresh on time, and watches the site from outside.
//
// 1. Refresh. GitHub runs scheduled workflows on a best-effort basis: on busy days the "every 15
//    minutes" schedule arrives late or only hourly. A Cloudflare cron trigger is punctual, so this
//    Worker asks GitHub to start the refresh every 15 minutes (cron "7,22,37,52 * * * *", set in the
//    Worker's settings); GitHub's own schedule is an hourly fallback.
// 2. Outside check. The health check runs inside the refresh, so if the refresh stops entirely,
//    nothing complains. Each time it fires, this Worker also checks that the site has published
//    recently (data/status.json), that the homepage answers, and that the warnings API answers,
//    and emails an alert through Cloudflare Email Routing:
//      - the site not updated: once when it passes 75 minutes, then once a day while it lasts;
//      - the homepage or warnings API not answering: at most every three hours while it lasts.
//    No storage needed: the timing rules keep alerts from repeating every 15 minutes.
//
// Secret (Worker settings, never in this repo): GITHUB_TOKEN, a fine-grained personal access token
// for Ralphg85ni/ireland-now only, with Repository permissions > Actions: Read and write.
// Email (optional; without it the Worker only logs problems): a "Send email" binding named
// ALERT_EMAIL, and a variable ALERT_TO set to a verified Email Routing destination address.
// No public endpoint: any web request gets a 404.
import { EmailMessage } from "cloudflare:email";

const DISPATCH = "https://api.github.com/repos/Ralphg85ni/ireland-now/actions/workflows/refresh.yml/dispatches";
const SITE = "https://irelandnow.org";
const API = "https://api.irelandnow.org/warnings";
const FROM = "monitor@irelandnow.org";

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(start(env, event.cron));
    ctx.waitUntil(watch(env, new Date(event.scheduledTime)));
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

async function get(url) {
  const r = await fetch(`${url}${url.includes("?") ? "&" : "?"}t=${Date.now()}`, {
    headers: { "User-Agent": "irelandnow-monitor" }, cf: { cacheTtl: 0 },
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r;
}

async function watch(env, now) {
  const problems = [];
  let siteAgeMin = null;
  try {
    const s = await (await get(`${SITE}/data/status.json`)).json();
    siteAgeMin = (now - Date.parse(s.generated_utc)) / 60000;
  } catch (e) {
    problems.push({ kind: "down", text: `The status file at ${SITE}/data/status.json couldn't be read (${e.message}).` });
  }
  try { await get(`${SITE}/`); }
  catch (e) { problems.push({ kind: "down", text: `The homepage didn't answer (${e.message}).` }); }
  try { await (await get(API)).json(); }
  catch (e) { problems.push({ kind: "down", text: `The warnings API didn't answer (${e.message}).` }); }

  // Site not updating: alert when it first passes 75 minutes, then once a day.
  if (siteAgeMin !== null && siteAgeMin >= 75) {
    const firstCrossing = siteAgeMin < 90;
    const daily = siteAgeMin >= 1440 && siteAgeMin % 1440 < 15;     // one check falls in each window
    if (firstCrossing || daily) {
      problems.push({ kind: "stale", text: `The site hasn't updated for ${Math.round(siteAgeMin)} minutes.` });
    } else {
      console.log(`site still not updated (${Math.round(siteAgeMin)} min); already alerted`);
    }
  }
  if (!problems.length) {
    console.log(`site ok (updated ${siteAgeMin === null ? "?" : Math.round(siteAgeMin)} min ago)`);
    return;
  }
  // "Down" problems: at most every three hours (on the :07 check of hours divisible by three).
  const downOk = now.getUTCMinutes() < 15 && now.getUTCHours() % 3 === 0;
  const send = problems.filter(p => p.kind === "stale" || downOk);
  for (const p of problems) console.error(`problem: ${p.text}`);
  if (!send.length) return;
  await alert(env, send.map(p => p.text), now);
}

async function alert(env, lines, now) {
  if (!env.ALERT_EMAIL || !env.ALERT_TO) {
    console.error("no email binding (ALERT_EMAIL) or ALERT_TO; alert only logged");
    return;
  }
  const subject = "Ireland Now: " + (lines[0].length > 70 ? lines[0].slice(0, 67) + "…" : lines[0]);
  const body = [
    ...lines, "",
    `Checked ${now.toISOString()} by the irelandnow-refresh-timer Worker.`,
    `Status page: ${SITE}/status/`,
    "What to do: docs/RUNBOOK.md in the repository.",
  ].join("\r\n");
  const raw = [
    `From: Ireland Now monitor <${FROM}>`,
    `To: ${env.ALERT_TO}`,
    `Subject: ${subject}`,
    `Date: ${now.toUTCString()}`,
    `Message-ID: <${now.getTime()}.${Math.random().toString(36).slice(2)}@irelandnow.org>`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=utf-8",
    "Content-Transfer-Encoding: 8bit",
    "",
    body,
  ].join("\r\n");
  try {
    await env.ALERT_EMAIL.send(new EmailMessage(FROM, env.ALERT_TO, raw));
    console.log(`alert emailed: ${subject}`);
  } catch (e) {
    console.error(`alert not sent: ${e.message}`);
  }
}
