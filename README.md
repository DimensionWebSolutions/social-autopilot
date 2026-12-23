# Social Autopilot

Agents that run Axonscape's Instagram from start to finish: they check the facts,
plan the week, write and design the posts, check them, publish them on time, read
the results and use what worked to plan the next week.

**Status: prototype, dry-run mode.** Everything runs end to end without touching
Instagram. Live posting is switched off until you turn it on (step 6).

---

## How it works

```
  Sunday 6 PM IST                                   every 30 min        Monday 9:30 AM IST
 ┌──────────┐  ┌─────────┐  ┌─────────┐  ┌──────────┐   ┌───────────┐     ┌──────────┐
 │ Research │─▶│ Planner │─▶│ Creator │─▶│ Reviewer │─▶ │ Publisher │ ──▶ │ Analyst  │
 └──────────┘  └─────────┘  └─────────┘  └──────────┘ ▲ └───────────┘     └──────────┘
  reads the     picks 14     writes copy   blocks any   │  posts each        reads reach,
  public site   posts: when, and designs   figure not   │  approved post     saves, shares;
  for changed   format,      slides and    in the facts │  at its time       shifts the
  facts         topic        Reels         file         │                    planner's mix
       ▲                                                │                        │
       │                                    you approve │                        │
       └───────────────────── learnings.json ◀──────────┴────────────────────────┘
```

| Agent | What it does | File |
|---|---|---|
| Research | Reads launchpad.axonscape.com/pricing, /report and /changelog each week and proposes fact changes | `autopilot/agents/research.py` |
| Planner | Plans 14 posts (2 a day at 10:00 and 20:30 IST): 8 single images, 4 carousels, 2 Reels, balanced across education, proof, product and relatable posts | `autopilot/agents/planner.py` |
| Creator | Writes captions, hashtags and slide text, renders 1080x1350 JPEG slides in the Launchpad style, and turns Reel slides into 9:16 video (with your ElevenLabs voice if you add a key) | `autopilot/agents/creator.py` |
| Reviewer | Blocks any post whose numbers aren't in `brand/facts.yaml`, that uses old prices, stale facts, stray links or anything that looks like a key, or that breaks Instagram's limits. With an AI key, Claude also fact-checks each post. A blocked post gets one automatic rewrite | `autopilot/agents/reviewer.py` |
| Publisher | Posts approved posts on time through Instagram's official API | `autopilot/agents/publisher.py`, `autopilot/platforms/instagram.py` |
| Analyst | Scores every post (saves and shares count most) and moves the planner toward what works | `autopilot/agents/analyst.py` |

**With an AI key** (Anthropic), the planner, creator, reviewer and research agents
use Claude (Claude Opus 5.6 by default) to write fresh posts every week from the facts file.
**Without one**, they use the 18 ready-made posts in `brand/library.yaml`. That's
how the demo runs.

**Your control points.** You approve each week before anything can post (a GitHub
issue arrives with the contact sheet every Sunday). Once you trust it, you can set
`approval: auto` in `config.yaml` and the reviewer's pass is enough.

---

## The demo (already run)

Open `demo/data/weeks/2026-12-27/`:

- `contact-sheet.jpg`: all 14 posts for Dec 27 to Jan 2 at a glance
- `summary.md`: every caption and hashtag set, with the facts each one uses
- `posts/<nn-topic>/`: the slides (`slide-1.jpg` …), Reels (`reel.mp4`) and `post.json`
- `../../publish_log.jsonl`: the exact Instagram API calls the publisher would make
- `../../learnings.json`: what the analyst learned (from **simulated** numbers)
- `demo/demo-log.txt`: the full run, including the next week's plan shifting toward
  what scored best

Run it yourself (Python 3.11+ and ffmpeg):

```
pip install -r requirements.txt
python -m autopilot demo --skip-research
python -m unittest discover tests
```

---

## One-time setup (about 30 minutes, done once by you)

### 1. Put the code on GitHub

1. Create a free GitHub account if you don't have one.
2. Create a new **public** repository called `social-autopilot`. Public is needed
   for free GitHub Pages, which serves the images Instagram downloads. No secrets
   are ever stored in the files.
3. Upload everything in this folder (keep the `.github` folder). Or ask Claude to
   push it for you.

### 2. Turn on GitHub Pages

Repository **Settings > Pages > Build and deployment > Source: GitHub Actions**.
Then in `config.yaml` set:

```
media_base_url: "https://<your-github-name>.github.io/social-autopilot/"
```

### 3. Connect Instagram (Meta developer app)

Axonscape must be an Instagram **professional account** (Business or Creator).

Done on 22 Dec 2026: app **Axonscape Autopilot**, owned by the Dimension Web
Solutions business portfolio, with Axonscape invited as an Instagram Tester.
New Meta apps use "API setup with Unified login", which needs a business portfolio.

1. On Axonscape: Instagram > Settings > Apps and websites > Tester Invites > Accept.
2. In the app: Use cases > Instagram API > API setup with Unified login >
   Generate access tokens > Add account, and log in as Axonscape.
3. Copy two things: the **Instagram user ID** and the **access token**.

Because only your own account uses this app, it can stay in development mode; you
shouldn't need Meta's app review, but check this when you set it up. Tokens last
60 days; the Monday job extends it (see `GH_PAT` below).

### 4. Add the secrets

Repository **Settings > Secrets and variables > Actions > New repository secret**:

| Secret | What it is | Needed? |
|---|---|---|
| `IG_USER_ID` | The Instagram user ID from step 3 | For live posting |
| `IG_ACCESS_TOKEN` | The access token from step 3 | For live posting |
| `AUTOPILOT_LIVE` | Type `no` for now. `yes` is one of the three live locks | Yes |
| `ANTHROPIC_API_KEY` | From platform.claude.com, so agents write new posts each week | Recommended |
| `ELEVENLABS_API_KEY` | So Reels get your voiceover (also set `voice.elevenlabs_voice_id` in `config.yaml`) | Optional |
| `GH_PAT` | A GitHub token with "Secrets: read and write" on this repo, so the extended Instagram token can be saved | Optional |

On the AI key: Claude Opus 5.6 needs your Anthropic organisation to allow 30-day
data retention. A week of posts is roughly $2 to $4 of API use (an estimate; it
depends on how much it rewrites). To run the agents on your own computer instead
of GitHub, sign in with `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`.

### 5. Try it

**Actions > Social Autopilot > Run workflow**:

1. `check-setup`: lists anything still missing
1. `verify-instagram`: checks the token works for Axonscape (posts nothing)
2. `demo`: the full loop with nothing posted
3. `make-week`: makes next week's real posts and opens an approval issue

### 6. Go live (only after you say yes)

1. Approve a week: Run workflow > `approve-week`, with the week's Sunday date.
2. In `config.yaml` set `live_posting: true`.
3. Change the `AUTOPILOT_LIVE` secret to `yes`.

From then on the 30-minute job posts each approved post at its time. To stop
everything at once, set `AUTOPILOT_LIVE` back to `no`.

---

## Reliability (added 22 Dec 2026)

- **The relay** (`.github/workflows/relay.yml`) is the scheduler. Each run queues
  the next one first, then waits up to 30 minutes and starts whatever is due:
  publishing at each post's exact time, making next week after Sunday 6 PM IST,
  reading results after Monday 9:30 AM IST, and a daily health check. GitHub's
  own schedule stays on only as a backup, because it can run late or not at all.
  Restart the relay any time: Actions > Autopilot relay > Run workflow.
- **No double posts.** Runs never overlap, each run starts from the latest saved
  state, and a post is marked "publishing" before it goes out. If a run dies
  mid-post, the next run checks Instagram for it before trying again.
- **Retries.** Temporary Meta errors are retried within the run. A post that
  still fails is tried again 10 minutes later, up to 3 times. A post more than
  6 hours late is skipped and reported, not posted late.
- **Alerts.** Any failure opens (or adds to) an issue called "Autopilot needs
  attention", and GitHub emails it to you.
- **Daily health check** (`python -m autopilot --live health`): the Instagram key
  works, when it and its data access expire (alert 10 days before), every image
  for the next 48 hours is online, nothing due soon is still waiting for your
  approval, and the relay ran recently.
- **Kill switch.** From the GitHub app on your phone, open an issue in this
  repository whose title starts with "stop" (or add the label `stop`). Nothing
  posts until you close it. Only issues opened by the repository owner count.
  For a full stop, set the `AUTOPILOT_LIVE` secret to `no`.
- **make-week runs once per week.** If next week already exists it isn't made
  again; use `redo-posts` to change posts.

---

## Accounts (added 22 Dec 2026)

The autopilot runs every account listed under `accounts:` in `config.yaml`.
An account posts only when it's `enabled: true`, its keys are in GitHub secrets,
and its week is approved (Actions > Run workflow > approve-week with the
account name, or `approval: auto`).

| Account | Platform | What it posts | Keys (GitHub secrets) |
|---|---|---|---|
| `axonscape` | Instagram | 2 posts a day, as before | `IG_USER_ID`, `IG_ACCESS_TOKEN` |
| `axonscape-threads` | Threads | A Threads copy of each Axonscape post, 90 minutes later: same images, text cut to 500 characters, the real link instead of "link in bio" | `THREADS_USER_ID`, `THREADS_ACCESS_TOKEN` |
| `ancientmind-facebook` | Facebook Page | 1 post a night at 9 PM IST: quotes, practices, reflections and the journals, in a night-time design | `AMC_FB_PAGE_ID`, `AMC_FB_PAGE_TOKEN` |

Ancient Mind Co quotes come word for word from public-domain books on Project
Gutenberg (Marcus Aurelius tr. Long, Epictetus, the Bhagavad Gita tr. Arnold,
the Dhammapada, the Tao Te Ching tr. Legge). The research step downloads them,
the writer picks from a sample, and the reviewer blocks any quote that isn't
found word for word in the book.

To add an account: add an entry under `accounts:` (see the examples), its brand
files under `brands/<name>/` if it has its own brand, and its secrets.

---

## Changing things

- **Facts**: `brand/facts.yaml`. Every number in a post must be here. When the
  research agent finds changes, they appear in `brand/facts.proposed.yaml` and in
  the weekly summary; copy over what's right.
- **Schedule and mix**: `config.yaml` (`slots`, `formats`, `pillars`).
- **Look**: `autopilot/render/design.py` (colours, fonts, footer) and
  `autopilot/render/templates.py` (slide layouts: hook, stat, myth, tip, rows, cta).
- **Ready-made posts**: `brand/library.yaml`.
- **More platforms**: add a file next to `autopilot/platforms/instagram.py` with
  the same three methods (`publish`, `insights`, `check_ready`).

## What's tested and what isn't

| Part | State |
|---|---|
| Planning, writing from the content bank, slide design, Reels, reviewer, approval, scheduling logic, analyst maths | Tested here (7 automated tests + the demo) |
| Claude writing, fact-checking and rewriting | Code path tested with a stand-in; not yet run with a real key |
| Instagram publishing, insights and token refresh | Written from Meta's documentation; not yet run against a real account |
| GitHub Actions workflow and Pages | Written, not yet run (needs your repository) |
| Research agent | Runs, but launchpad.axonscape.com is blocked from where this was built, so it has only been tested failing safely |
| Relay scheduler, retries, alerts, health check, kill switch | Tested offline (12 automated tests); relay started on GitHub 22 Dec |
| Trend tracking, comment replies, Stories, other platforms | Not built yet |

## Files

```
config.yaml                 settings (no secrets)
brand/facts.yaml            approved facts, with sources and dates
brand/library.yaml          18 ready-made posts (offline mode and style examples)
autopilot/agents/           research, planner, creator, reviewer, publisher, analyst
autopilot/platforms/        instagram.py (+ base.py for future platforms)
autopilot/render/           brand design system, slide templates, Reels, contact sheet, fonts
.github/workflows/          the free scheduler
tests/                      offline tests
data/                       live state (made by the scheduler)
demo/                       the dry-run demo
```

Fonts: Inter and DejaVu Sans Mono, both under open licences (see `autopilot/render/fonts/`).

## YouTube Shorts (Phase 2, switched off)

Each Axonscape Reel can also go to a YouTube channel as a Short, 2 hours after
Instagram (account `axonscape-youtube` in config.yaml). Only Reels become Shorts.
Nothing uploads until the account is switched on and its week is approved.

One-time setup (the Google account owner does this; it involves Google's terms):
1. In Google Cloud Console, create a project (for example "social-autopilot") and
   turn on **YouTube Data API v3**.
2. OAuth consent screen: type External, add your email as a test user, then press
   **Publish app** so it's "In production". (In Testing, keys stop after 7 days.)
   Google will say the app is unverified; that's fine for your own channels.
3. Credentials: create an **OAuth client ID** of type Web application with the
   redirect URI `https://developers.google.com/oauthplayground`.
4. Save the client ID and secret as GitHub secrets `YT_CLIENT_ID` and `YT_CLIENT_SECRET`.
5. For each channel: open the OAuth Playground, tick "Use your own OAuth credentials"
   (gear icon), paste the client ID and secret, authorise the scopes
   `https://www.googleapis.com/auth/youtube.upload` and
   `https://www.googleapis.com/auth/youtube.readonly`, pick the channel, exchange
   the code, and save the **refresh token** as the GitHub secret named in that
   account's `secrets:` (for example `YT_AXONSCAPE_REFRESH_TOKEN`).
6. Run the workflow with action `verify-youtube` (uploads nothing) to check it.
