# Daily job digest (free, personal use)

Every morning (8:00 AM IST) this project emails you one digest of new design jobs:

- **Sections:** AI Builder, India, Remote, Abroad
- **Tiers:** Best fit (A), Related (B), Stretch (C), each with a match score and "Check" flags
- **Extras:** one-click search links for LinkedIn, Indeed, Naukri and more, cover-note drafts, an answer bank, follow-up reminders
- **Runs on:** GitHub Actions (free). Nothing runs on your computer.

It **finds and prepares**. You apply yourself. It never logs in to job sites, scrapes them, or submits applications.

## Where jobs come from

| Source | How | Needs |
|---|---|---|
| Adzuna (India + abroad) | official API | free API key |
| Remotive, We Work Remotely | public API / RSS | nothing |
| Company boards (Greenhouse, Lever, Ashby) | public job APIs | company slugs in `config.yaml` |
| LinkedIn, Indeed, Naukri, Foundit, ... | **their own alert emails**, read from one Gmail label | Gmail app password |
| Everything else | "Search now" links in the email | nothing |

## Setup (about 30 minutes)

### 1. Create a PRIVATE GitHub repo
Upload this whole folder (keep the `.github` folder). Make it **private**. It stores your job history and tracker. Do not add your resume or phone number to the repo.

### 2. Get an Adzuna key
Sign up free at https://developer.adzuna.com and copy the **app id** and **app key**.

### 3. Gmail app password
1. Turn on 2-Step Verification for the Gmail account.
2. Go to https://myaccount.google.com/apppasswords and create an app password.
3. If IMAP is switched off in Gmail settings (Settings > Forwarding and POP/IMAP), turn it on.

Safer option: create a **separate Gmail account just for job alerts** and use it here. An app password can access the whole mailbox (the code only opens one label, read-only), so keeping job email apart limits the damage if the secret ever leaks. You can revoke the app password at any time.

### 4. Add GitHub secrets
Repo > Settings > Secrets and variables > Actions > New repository secret:

| Name | Value |
|---|---|
| `ADZUNA_APP_ID` | from step 2 |
| `ADZUNA_APP_KEY` | from step 2 |
| `GMAIL_ADDRESS` | the Gmail address |
| `GMAIL_APP_PASSWORD` | the 16-character app password |
| `DIGEST_TO` | optional: send the digest to a different address |

### 5. Create job alerts and the Gmail label
1. On each platform (LinkedIn, Indeed, Naukri, Foundit, ...), run a search for your roles and locations and turn on **email alerts** (daily).
2. Open one alert email in Gmail and note the **From** address.
3. In Gmail, create a filter on that From address: **Apply the label** `JobAlerts` (create it). Do the same for each platform. The label name must match `gmail_alerts.label` in `config.yaml`.
4. Filter on specific alert senders only. Do not label all mail from a platform.

### 6. Edit your settings
- `config.yaml`: roles, exclusions, cities, countries, search links.
- `answer_bank.yaml`: replace every `TODO` (notice period, expected salary, links). No phone numbers or ID numbers.
- Optional: add company boards in `config.yaml` under `company_boards.companies`. The slug is in the careers link: `boards.greenhouse.io/<slug>`, `jobs.lever.co/<slug>`, `jobs.ashbyhq.com/<slug>`.

### 7. First run (dry run)
Repo > Actions > **Daily job digest** > Run workflow > tick **Dry run** > Run.
When it finishes, download the **digest-preview** artifact and open `digest.html`. A dry run sends nothing and saves nothing. The "Sources:" line at the bottom tells you which sources worked.

Then run it once more without dry run. You should get the email. After that it runs by itself every day.

## Day to day

- **Apply:** click a job, apply on the site yourself, using the cover-note draft and answer bank.
- **Track:** open `state/tracker.csv` on GitHub (pencil icon). Set `status` to `applied` and `applied_on` to a date like `2026-11-20`. After 7 days (`followup_days`) it appears under "Follow-ups due" until you change the status again (for example `followed-up` or `interview`).
- **Tune:** if the email has too much noise, add terms to `exclude_soft` / `exclude_hard`. If it misses roles, add titles to `tier_a/b/c`.
- **Section cap:** only 15 jobs per section are sent. Extra matches are not marked as seen, so they can appear tomorrow while still listed at the source.

## Run on your own computer (optional)

```
pip install -r requirements.txt
python main.py --demo           # preview the email layout with sample jobs, no network
python main.py --dry-run        # real fetch, writes out/digest.html, sends nothing
python main.py --debug-alerts   # show what the Gmail alert parsers find (set GMAIL_* env vars first)
python -m unittest discover -s tests
```

## What was NOT tested live

This project was built and tested without internet access. The filters, scoring, dedupe, tracker, email layout and parsers are covered by tests with sample data. These parts depend on outside services and **must be confirmed on your first dry run**:

- Adzuna search parameters and response fields
- Remotive's `design` category and the We Work Remotely RSS address
- Greenhouse, Lever and Ashby response fields
- The **alert-email parsers**. Real LinkedIn/Naukri/Indeed layouts may differ and change over time. Use `--debug-alerts`; if a platform returns 0 jobs, keep the saved file from `debug/` and ask for a parser fix.
- The search-link formats for each site (open each link once; edit or delete any that fail)
- Gmail IMAP access with your account

A source that fails never stops the others. The digest shows its status, adds a warning, and the Action run is marked failed so GitHub notifies you.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Gmail label 'JobAlerts' not found` | Create the label; check the spelling in `config.yaml` |
| `Adzuna rejected the API key` | Re-check both secrets |
| Gmail login fails | App password needs 2-Step Verification; remove spaces; check IMAP is on |
| Alerts return 0 jobs | Run `--debug-alerts` locally and look at `debug/*.html` |
| Digest never arrives | Check Actions > latest run; check Gmail spam |
| Too many "Check" jobs | Edit `check_terms` or the generic-"designer" rule in `filters.py` |
| Schedule stopped | GitHub pauses scheduled runs in *public* repos after 60 days without activity. Keep the repo private; if runs stop anyway, re-enable the workflow in the Actions tab |

## Rules this project follows

- No scraping of LinkedIn, Indeed, Naukri or other boards, and no logging in to them. Alert emails are your own mail, read read-only.
- No auto-applying. Cover notes are templates built only from `config.yaml`; check them before sending.
- Remotive requires a link back and credit. The email links to each original posting and credits Remotive. Check each source's current terms before changing how you use it.
- Secrets live only in GitHub Secrets. Never paste them into files.
