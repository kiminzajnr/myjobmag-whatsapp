# 🖥️ Daily Tech Jobs → WhatsApp (MyJobMag Kenya)

Automatically scrapes ICT/technology jobs from [MyJobMag Kenya](https://www.myjobmag.co.ke/jobs-by-field/information-technology) every morning and sends them to your WhatsApp — for free, using **CallMeBot** and **GitHub Actions**.

---

## 📁 Files
```
myjobmag-whatsapp/
├── scraper.py                        ← main script
├── requirements.txt
└── .github/
    └── workflows/
        └── daily_jobs.yml            ← GitHub Actions schedule
```

---

## 🚀 Setup (one-time, ~10 minutes)

### Step 1 — Activate CallMeBot on your WhatsApp

1. Save this number in your phone contacts: **+34 644 51 47 53** (name it anything, e.g. "CallMeBot")
2. Send **exactly** this message to that contact on WhatsApp:
   ```
   I allow callmebot to send me messages
   ```
3. You'll receive a reply with your personal **API key** (looks like: `1234567`). Save it!

> ⚠️ Your WhatsApp number must include the country code, e.g. `254712345678` (no `+` sign).

---

### Step 2 — Create a GitHub repository

1. Go to [github.com](https://github.com) → **New repository**
2. Name it `myjobmag-whatsapp` (private is fine)
3. Upload all the files from this folder into the repo (maintaining the folder structure)

---

### Step 3 — Add your secrets to GitHub

1. In your GitHub repo, go to **Settings → Secrets and variables → Actions**
2. Click **New repository secret** and add these two:

| Secret Name         | Value                                      |
|---------------------|--------------------------------------------|
| `WHATSAPP_PHONE`    | Your number with country code, e.g. `254712345678` |
| `CALLMEBOT_APIKEY`  | The API key you received from CallMeBot    |

---

### Step 4 — Test it immediately

1. Go to your repo → **Actions** tab
2. Click **Daily Tech Jobs to WhatsApp**
3. Click **Run workflow → Run workflow**
4. Check your WhatsApp — you should receive a message within ~30 seconds! ✅

---

## ⏰ Schedule

The workflow runs automatically every day at **7:00 AM Nairobi time (EAT)**.

To change the time, edit `.github/workflows/daily_jobs.yml` and adjust the cron line:
```yaml
- cron: "0 4 * * *"   # 04:00 UTC = 07:00 EAT (Nairobi)
```
Use [crontab.guru](https://crontab.guru) to generate a different schedule.

---

## 🛠️ Customisation

| What to change        | Where                          |
|-----------------------|--------------------------------|
| Max jobs per message  | `MAX_JOBS = 10` in `scraper.py` |
| Job category          | Change `JOBS_URL` in `scraper.py` |
| Delivery time         | `cron:` line in `daily_jobs.yml` |

### Other job category URLs you can use:
- All jobs: `https://www.myjobmag.co.ke/jobs`
- Finance: `https://www.myjobmag.co.ke/jobs-by-field/finance-accounting-audit`
- Engineering: `https://www.myjobmag.co.ke/jobs-by-field/engineering-technical`
- Nairobi only: `https://www.myjobmag.co.ke/cp/jobs-nairobi`

---

## ❓ Troubleshooting

**No message received?**
- Check the Actions run log for errors (red ✗ icon)
- Make sure you completed Step 1 (CallMeBot activation) correctly
- Verify your secrets are saved without spaces or `+` in the phone number

**"Failed to send: 400" error?**
- Your CallMeBot API key may be wrong — try re-activating by messaging CallMeBot again

**No jobs scraped (0 found)?**
- MyJobMag may have updated their HTML structure; open an issue or re-run `scraper.py` locally to debug
