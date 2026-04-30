# Morning Briefing

A daily email briefing sent at 6am via GitHub Actions.

## What it includes
- Accurate hourly weather chart for London (Open-Meteo API)
- Today's Google Calendar events
- Birthday alerts for the coming week
- Kids' activity suggestions on Wednesdays and Fridays
- A daily intention written by Claude

## Setup (one-time, ~15 minutes)

### Step 1 — Create a GitHub repository
1. Go to github.com and sign in (or create a free account)
2. Click **New repository** → name it `morning-briefing` → Private → Create
3. Upload these files to it (drag and drop in the GitHub UI)

### Step 2 — Get a Google OAuth credentials file
1. Go to console.cloud.google.com
2. Create a new project (call it "Morning Briefing")
3. Go to **APIs & Services → Enable APIs**
   - Enable: **Google Calendar API**
   - Enable: **Gmail API**
4. Go to **APIs & Services → OAuth consent screen**
   - Choose External → fill in app name → add your Gmail as a test user
5. Go to **APIs & Services → Credentials**
   - Click **Create Credentials → OAuth client ID**
   - Application type: **Desktop app**
   - Download the JSON → rename it `credentials.json`

### Step 3 — Generate your Google token (run once locally)
Make sure Python 3 is installed, then:
```bash
pip install google-auth-oauthlib google-api-python-client
python google_auth_setup.py
```
This opens your browser → log in with your Google account → approve access.
It saves `token.json`.

### Step 4 — Add secrets to GitHub
In your GitHub repo → **Settings → Secrets and variables → Actions → New secret**:

| Secret name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | Your key from console.anthropic.com |
| `GOOGLE_CREDENTIALS_JSON` | Full contents of `credentials.json` |
| `GOOGLE_TOKEN_JSON` | Full contents of `token.json` |

### Step 5 — Test it
Go to your repo → **Actions** tab → **Morning Briefing** → **Run workflow**
Check your inbox within ~30 seconds!

## Timing note
The cron runs at 6:00 UTC. This is:
- 6:00 AM in winter (GMT)
- 7:00 AM in summer (BST)
To get 6am year-round, change the cron to `0 5 * * *` in summer or use a London-aware cron like `0 6 * * *` and accept the 1hr shift seasonally.
