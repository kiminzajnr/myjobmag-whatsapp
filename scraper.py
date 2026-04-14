import os
import smtplib
import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from datetime import date, datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── CONFIG ────────────────────────────────────────────────────────────────────
GMAIL_ADDRESS  = os.environ["GMAIL_ADDRESS"]
GMAIL_APP_PASS = os.environ["GMAIL_APP_PASS"]
TO_EMAIL       = os.environ.get("TO_EMAIL", GMAIL_ADDRESS)
# ─────────────────────────────────────────────────────────────────────────────

HEADERS  = {"User-Agent": "Mozilla/5.0 (compatible; JobBot/1.0)"}
MAX_JOBS = 40

SOURCES = {
    "myjobmag":       "https://www.myjobmag.co.ke/jobs-by-field/information-technology",
    "remoteok_devops": "https://remoteok.com/api?tags=devops",
    "remoteok_sre":    "https://remoteok.com/api?tags=sre",
    "wwr":             "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
}

# ── ERICK'S PROFILE SCORING ──────────────────────────────────────────────────

EXACT_ROLES = [
    "devops engineer", "site reliability engineer", "sre engineer",
    "platform engineer", "cloud engineer", "infrastructure engineer",
    "devsecops engineer", "cloud devops", "devops architect",
    "cloud architect", "solutions architect",
]

HIGH_KEYWORDS = [
    "devops", "sre", "site reliability", "platform engineering",
    "kubernetes", "k8s", "docker", "terraform", "aws",
    "cloud infrastructure", "cloud native",
    "ci/cd", "cicd", "continuous integration", "continuous delivery",
    "prometheus", "grafana", "observability", "devsecops",
    "python", "bash", "linux",
]

MED_KEYWORDS = [
    "software engineer", "systems engineer",
    "backend engineer", "backend developer",
    "microservices", "automation", "ansible", "helm",
    "jenkins", "gitlab", "github actions", "argocd", "istio",
    "azure", "gcp", "cloud", "infrastructure", "reliability",
    "integration engineer", "soa", "tibco",
    "alerting", "monitoring",
]

EXCLUDE_KEYWORDS = [
    "helpdesk", "help desk", "it support", "ict support", "technical support",
    "it officer", "ict officer", "network administrator",
    "secretary", "administrator", "receptionist", "accountant",
    "data entry", "sales", "marketing", "procurement",
    "analyst", "auditor", "compliance",
    "intern", "attachment", "internship",
    "nurse", "doctor", "medical", "teacher", "lecturer",
    "volunteer", "unpaid", "pro bono",
    "wordpress", "formateur", "trainer", "budget specialist", "research executive",
]

MIN_SCORE = 2


def score_job(title, company):
    text  = (title + " " + company).lower()
    score = 0
    for role in EXACT_ROLES:
        if role in text:
            score += 8
    for kw in HIGH_KEYWORDS:
        if kw in text:
            score += 3
    for kw in MED_KEYWORDS:
        if kw in text:
            score += 2
    for kw in EXCLUDE_KEYWORDS:
        if kw in text:
            score -= 5
    return score


def relevance_label(score):
    if score >= 9:
        return ("🔥 Top Match", "#28a745")
    elif score >= 6:
        return ("⭐ Good Match", "#0066cc")
    elif score >= 3:
        return ("✅ Relevant", "#6c757d")
    else:
        return ("", "")


def parse_posted_date(text):
    text  = text.strip()
    today = date.today()
    for fmt in ("%d %B %Y", "%d %B", "%d %b %Y", "%d %b", "%Y-%m-%dT%H:%M:%S%z",
                "%Y-%m-%dT%H:%M:%SZ", "%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z"):
        try:
            d = datetime.strptime(text[:25], fmt)
            return d.date() if hasattr(d, 'date') else d
        except ValueError:
            continue
    # try ISO format
    try:
        return datetime.fromisoformat(text[:19]).date()
    except Exception:
        pass
    return None


# ── SCRAPERS ─────────────────────────────────────────────────────────────────

def fetch_myjobmag():
    """Scrape MyJobMag Kenya ICT jobs."""
    jobs = []
    try:
        resp = requests.get(SOURCES["myjobmag"], headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup       = BeautifulSoup(resp.text, "html.parser")
        seen_links = set()
        today      = date.today()
        yesterday  = today - timedelta(days=1)

        for a in soup.select("h2 a[href*='/job/'], h3 a[href*='/job/']"):
            full_title = a.get_text(strip=True)
            link = a.get("href", "")
            if not link.startswith("http"):
                link = "https://www.myjobmag.co.ke" + link
            if link in seen_links:
                continue
            seen_links.add(link)

            parent = a.find_parent("li") or a.find_parent("div")
            posted_date = None
            if parent:
                date_tag = parent.select_one("li.date, span.date, .job-date, time, [class*='date'], li:last-child")
                if date_tag:
                    posted_date = parse_posted_date(date_tag.get_text(strip=True))

            if posted_date and posted_date < yesterday:
                continue

            title, company = (full_title.rsplit(" at ", 1) if " at " in full_title
                              else (full_title, "—"))

            jobs.append({
                "title": title.strip(), "company": company.strip(),
                "link": link, "posted_date": posted_date,
                "source": "🇰🇪 MyJobMag Kenya", "remote": False,
            })
            if len(jobs) >= MAX_JOBS:
                break
    except Exception as e:
        print(f"  ⚠️  MyJobMag fetch failed: {e}")
    return jobs


def fetch_remoteok():
    """Fetch remote DevOps/SRE jobs from RemoteOK public API."""
    jobs = []
    seen = set()
    today    = date.today()
    week_ago = today - timedelta(days=7)

    for tag, url in [("devops", SOURCES["remoteok_devops"]), ("sre", SOURCES["remoteok_sre"])]:
        try:
            resp = requests.get(url, headers={**HEADERS, "Accept": "application/json"}, timeout=20)
            resp.raise_for_status()
            data = resp.json()

            for item in data:
                if not isinstance(item, dict):
                    continue
                link = item.get("url") or item.get("apply_url", "")
                if not link or link in seen:
                    continue
                seen.add(link)

                title   = item.get("position", "")
                company = item.get("company", "—")
                if not title:
                    continue

                # Date
                epoch = item.get("epoch") or item.get("date")
                posted_date = None
                if epoch:
                    try:
                        posted_date = datetime.utcfromtimestamp(int(epoch)).date()
                    except Exception:
                        pass

                if posted_date and posted_date < week_ago:
                    continue

                jobs.append({
                    "title": title, "company": company,
                    "link": link, "posted_date": posted_date,
                    "source": "🌍 RemoteOK", "remote": True,
                })
        except Exception as e:
            print(f"  ⚠️  RemoteOK ({tag}) fetch failed: {e}")
    return jobs


def fetch_weworkremotely():
    """Fetch remote DevOps/SRE jobs from We Work Remotely RSS feed."""
    jobs = []
    today    = date.today()
    week_ago = today - timedelta(days=7)
    try:
        resp = requests.get(SOURCES["wwr"], headers=HEADERS, timeout=20)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)

        for item in root.findall(".//item"):
            title_el   = item.find("title")
            link_el    = item.find("link")
            pubdate_el = item.find("pubDate")

            if title_el is None or link_el is None:
                continue

            raw_title = title_el.text or ""
            # WWR format: "Company: Job Title"
            if ": " in raw_title:
                parts   = raw_title.split(": ", 1)
                company = parts[0].strip()
                title   = parts[1].strip()
            else:
                title, company = raw_title, "—"

            link = link_el.text or ""
            posted_date = None
            if pubdate_el is not None and pubdate_el.text:
                posted_date = parse_posted_date(pubdate_el.text.strip())

            if posted_date and posted_date < week_ago:
                continue

            jobs.append({
                "title": title, "company": company,
                "link": link, "posted_date": posted_date,
                "source": "🌍 We Work Remotely", "remote": True,
            })
    except Exception as e:
        print(f"  ⚠️  WeWorkRemotely fetch failed: {e}")
    return jobs


# ── EMAIL BUILDER ─────────────────────────────────────────────────────────────

def make_rows(jobs, today):
    rows = ""
    for i, job in enumerate(jobs, 1):
        bg = "#ffffff" if i % 2 == 0 else "#f9f9f9"

        if job["posted_date"] == today:
            freshness = "<span style='background:#28a745;color:#fff;font-size:10px;padding:2px 6px;border-radius:10px;margin-left:5px;'>Today</span>"
        elif job["posted_date"]:
            freshness = "<span style='background:#6c757d;color:#fff;font-size:10px;padding:2px 6px;border-radius:10px;margin-left:5px;'>Yesterday</span>"
        else:
            freshness = ""

        label, color = relevance_label(job["score"])
        relevance = f"<span style='background:{color};color:#fff;font-size:10px;padding:2px 7px;border-radius:10px;margin-left:4px;'>{label}</span>" if label else ""

        remote_badge = "<span style='background:#6f42c1;color:#fff;font-size:10px;padding:2px 6px;border-radius:10px;margin-left:4px;'>Remote</span>" if job.get("remote") else ""
        source_badge = f"<span style='color:#aaa;font-size:11px;margin-left:4px;'>{job['source']}</span>"

        rows += f"""
        <tr style="background:{bg};">
            <td style="padding:12px 16px;">
                <a href="{job['link']}" style="color:#0066cc;text-decoration:none;font-weight:600;">{job['title']}</a>
                {freshness}{relevance}{remote_badge}<br>
                <span style="font-size:11px;color:#888;">{source_badge}</span>
            </td>
            <td style="padding:12px 16px;color:#444;font-size:13px;">{job['company']}</td>
        </tr>"""
    return rows


def table_block(title, subtitle, rows, empty_msg):
    if not rows:
        rows = f"<tr><td colspan='2' style='padding:20px;text-align:center;color:#888;font-size:13px;'>{empty_msg}</td></tr>"
    return f"""
    <tr>
      <td style="padding:20px 32px 4px;">
        <h2 style="margin:0;font-size:16px;color:#1a1a2e;">{title}</h2>
        <p style="margin:4px 0 10px;color:#888;font-size:12px;">{subtitle}</p>
        <table width="100%" cellpadding="0" cellspacing="0"
               style="border-collapse:collapse;border:1px solid #e0e0e0;border-radius:6px;overflow:hidden;">
          <tr style="background:#0066cc;">
            <th style="padding:10px 16px;color:#fff;text-align:left;font-size:13px;width:70%;">Job Title</th>
            <th style="padding:10px 16px;color:#fff;text-align:left;font-size:13px;">Company</th>
          </tr>
          {rows}
        </table>
      </td>
    </tr>"""


def build_email(all_jobs):
    today_str = date.today().strftime("%A, %d %B %Y")
    today     = date.today()

    matched = [j for j in all_jobs if j["score"] >= MIN_SCORE]
    others  = [j for j in all_jobs if j["score"] < MIN_SCORE]

    # Split matched into local vs remote
    local_matched  = [j for j in matched if not j["remote"]]
    remote_matched = [j for j in matched if j["remote"]]
    local_other    = [j for j in others  if not j["remote"] and j["score"] >= 0]  # all Kenya tech jobs
    remote_other   = [j for j in others  if j["remote"] and 0 < j["score"] < MIN_SCORE]  # remote: score > 0 only

    total = len(all_jobs)

    b1 = table_block("🎯 Kenya – Matched for You",
                     f"{len(local_matched)} job(s) matched your DevOps/SRE profile",
                     make_rows(local_matched, today),
                     "No matching Kenya jobs in the last 24 hours.")

    b2 = table_block("🌍 Remote – Matched for You",
                     f"{len(remote_matched)} remote job(s) from global companies — work from Kenya",
                     make_rows(remote_matched, today),
                     "No matching remote jobs in the last 24 hours.")

    b3 = table_block("📋 Kenya – Other Tech Jobs",
                     f"{len(local_other)} other Kenya tech jobs posted today — low profile match but included so you miss nothing",
                     make_rows(local_other, today),
                     "No other Kenya tech jobs found.")

    b4 = table_block("📋 Remote – Other Tech Jobs",
                     f"{len(remote_other)} other remote tech jobs — low profile match",
                     make_rows(remote_other, today),
                     "No other remote tech jobs found.")

    html = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:0;background:#f0f2f5;font-family:Arial,sans-serif;">
      <table width="100%" cellpadding="0" cellspacing="0" style="padding:30px 0;background:#f0f2f5;">
        <tr><td align="center">
          <table width="660" cellpadding="0" cellspacing="0"
                 style="background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08);">

            <tr>
              <td style="background:#0066cc;padding:28px 32px;">
                <h1 style="margin:0;color:#fff;font-size:22px;">🖥️ Tech Jobs – Kenya & Remote</h1>
                <p style="margin:6px 0 0;color:#cce0ff;font-size:14px;">{today_str} · Kenya: last 24hrs · Remote: last 7 days · {total} total jobs</p>
              </td>
            </tr>

            <tr>
              <td style="padding:14px 32px 4px;">
                <p style="margin:0;color:#555;font-size:13px;">
                  🔥 <strong>Top Match</strong> &nbsp;|&nbsp;
                  ⭐ <strong>Good Match</strong> &nbsp;|&nbsp;
                  ✅ <strong>Relevant</strong> &nbsp;|&nbsp;
                  <span style="background:#6f42c1;color:#fff;font-size:10px;padding:2px 6px;border-radius:10px;">Remote</span> = work from Kenya
                </p>
              </td>
            </tr>

            {b1}
            {b2}
            {b3}
            {b4}

            <tr>
              <td style="padding:20px 32px 28px;text-align:center;">
                <a href="https://www.myjobmag.co.ke/jobs-by-field/information-technology"
                   style="display:inline-block;background:#0066cc;color:#fff;padding:11px 22px;
                          border-radius:6px;text-decoration:none;font-size:13px;font-weight:bold;margin:4px;">
                  MyJobMag Kenya →
                </a>
                <a href="https://remoteok.com/remote-devops-jobs"
                   style="display:inline-block;background:#6f42c1;color:#fff;padding:11px 22px;
                          border-radius:6px;text-decoration:none;font-size:13px;font-weight:bold;margin:4px;">
                  RemoteOK →
                </a>
                <a href="https://weworkremotely.com/categories/remote-devops-sysadmin-jobs"
                   style="display:inline-block;background:#444;color:#fff;padding:11px 22px;
                          border-radius:6px;text-decoration:none;font-size:13px;font-weight:bold;margin:4px;">
                  WeWorkRemotely →
                </a>
              </td>
            </tr>

            <tr>
              <td style="background:#f0f2f5;padding:16px 32px;text-align:center;">
                <p style="margin:0;color:#999;font-size:12px;">
                  Personalised for Erick Kiminza · DevOps & SRE · Powered by GitHub Actions
                </p>
              </td>
            </tr>

          </table>
        </td></tr>
      </table>
    </body>
    </html>
    """
    return html


# ── SEND ──────────────────────────────────────────────────────────────────────

def send_email(html_body, job_count):
    today   = date.today().strftime("%d %b %Y")
    subject = f"🖥️ {job_count} Tech Jobs (Kenya + Remote) – {today}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = GMAIL_ADDRESS
    msg["To"]      = TO_EMAIL
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASS)
        server.sendmail(GMAIL_ADDRESS, TO_EMAIL, msg.as_string())

    print(f"✅ Email sent to {TO_EMAIL} with {job_count} jobs!")


# ── MAIN ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🔍 Fetching jobs from all sources...")

    print("  → MyJobMag Kenya")
    kenya_jobs = fetch_myjobmag()
    print(f"     {len(kenya_jobs)} job(s) found")

    print("  → RemoteOK (DevOps + SRE)")
    remote_ok_jobs = fetch_remoteok()
    print(f"     {len(remote_ok_jobs)} job(s) found")

    print("  → We Work Remotely")
    wwr_jobs = fetch_weworkremotely()
    print(f"     {len(wwr_jobs)} job(s) found")

    all_jobs = kenya_jobs + remote_ok_jobs + wwr_jobs

    # Score all jobs
    for job in all_jobs:
        job["score"] = score_job(job["title"], job["company"])

    # Deduplicate by title + company
    seen_tc = set()
    deduped = []
    for j in all_jobs:
        key = (j["title"].lower().strip(), j["company"].lower().strip())
        if key not in seen_tc:
            seen_tc.add(key)
            deduped.append(j)
    all_jobs = deduped

    # Drop negative-scored jobs entirely
    all_jobs = [j for j in all_jobs if j["score"] >= 0]

    # Sort: matched first (by score desc), then others
    all_jobs.sort(key=lambda j: (j["score"] >= MIN_SCORE, j["score"], j["posted_date"] or date.min), reverse=True)

    print(f"\n📊 Total: {len(all_jobs)} jobs")
    for j in all_jobs:
        label, _ = relevance_label(j["score"])
        flag = "🌍" if j["remote"] else "🇰🇪"
        print(f"  {flag} [{j['score']:2d}pts] {label:12s}  {j['title']} @ {j['company']}")

    html = build_email(all_jobs)
    send_email(html, len(all_jobs))
