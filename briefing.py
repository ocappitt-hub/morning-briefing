#!/usr/bin/env python3
"""
Morning Briefing — sends a daily personalised email via Gmail.
Runs via GitHub Actions at 6am London time.
"""

import os, json, base64, datetime, requests
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import anthropic

# ── Config ────────────────────────────────────────────────────────────────────
RECIPIENT_EMAIL = "ocappitt@gmail.com"
YOUR_NAME       = "Olivier"
TIMEZONE        = "Europe/London"
LAT, LON        = 51.5074, -0.1278   # London

# Days when kids are home (0=Mon … 6=Sun)
KIDS_HOME_DAYS = {1, 4}  # Wednesday=2, Friday=4  (Python: Mon=0)
# Actually Wed=2, Fri=4 in Python's weekday()
KIDS_HOME_DAYS = {2, 4}

KIDS_ACTIVITIES = [
    "Visit a local playground while the weather holds",
    "Bake something together — banana muffins or simple biscuits",
    "Soft play if you need a contained, high-energy option",
    "A nature walk with a simple scavenger hunt list",
    "Messy play at home — paint, playdough, or water play in the garden",
    "Visit a free museum (Natural History, Science Museum, V&A are great)",
    "Den building indoors with cushions and blankets",
    "Bubble play in the garden or bath with food colouring",
    "Visit a farm or city farm nearby",
    "Story time at the local library followed by a park run",
]

# ── Google Auth ───────────────────────────────────────────────────────────────
def get_google_services():
    creds_json = os.environ["GOOGLE_CREDENTIALS_JSON"]
    token_json  = os.environ["GOOGLE_TOKEN_JSON"]

    creds = Credentials.from_authorized_user_info(
        json.loads(token_json),
        scopes=[
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/gmail.send",
        ]
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    calendar = build("calendar", "v3", credentials=creds)
    gmail    = build("gmail",    "v1", credentials=creds)
    return calendar, gmail

# ── Calendar ──────────────────────────────────────────────────────────────────
def get_todays_events(calendar, today):
    start = today.isoformat() + "T00:00:00+01:00"
    end   = today.isoformat() + "T23:59:59+01:00"
    result = calendar.events().list(
        calendarId="primary",
        timeMin=start,
        timeMax=end,
        singleEvents=True,
        orderBy="startTime",
        timeZone=TIMEZONE,
    ).execute()
    events = result.get("items", [])
    if not events:
        return []
    out = []
    for e in events:
        start_dt = e["start"].get("dateTime", e["start"].get("date", ""))
        if "T" in start_dt:
            t = datetime.datetime.fromisoformat(start_dt).strftime("%-I:%M %p")
        else:
            t = "All day"
        out.append(f"{t} — {e.get('summary', 'Untitled')}")
    return out

def get_week_birthdays(calendar, today):
    week_end = today + datetime.timedelta(days=7)
    result = calendar.events().list(
        calendarId="primary",
        timeMin=today.isoformat() + "T00:00:00+01:00",
        timeMax=week_end.isoformat() + "T23:59:59+01:00",
        singleEvents=True,
        eventTypes=["birthday"],
        timeZone=TIMEZONE,
    ).execute()
    birthdays = []
    for e in result.get("items", []):
        date_str = e["start"].get("date", "")
        if date_str:
            bday = datetime.date.fromisoformat(date_str)
            days_away = (bday - today).days
            birthdays.append({
                "name": e.get("summary", "Someone"),
                "date": bday.strftime("%-d %B"),
                "days_away": days_away,
            })
    return birthdays

# ── Weather ───────────────────────────────────────────────────────────────────
def get_weather(today):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "temperature_2m,precipitation_probability,weathercode",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weathercode",
        "timezone": TIMEZONE,
        "forecast_days": 3,
        "temperature_unit": "celsius",
    }
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()

    today_str = today.isoformat()
    hourly = data["hourly"]

    # Extract hours for today: 6am, 9am, 12pm, 3pm, 6pm, 9pm
    target_hours = [6, 9, 12, 15, 18, 21]
    hour_data = []
    for i, t in enumerate(hourly["time"]):
        if t.startswith(today_str):
            hour = int(t[11:13])
            if hour in target_hours:
                hour_data.append({
                    "hour": hour,
                    "label": datetime.time(hour).strftime("%-I%p").lower(),
                    "temp": round(hourly["temperature_2m"][i]),
                    "rain_pct": hourly["precipitation_probability"][i],
                    "code": hourly["weathercode"][i],
                })

    # Daily summary (today + tomorrow)
    daily = data["daily"]
    today_idx = daily["time"].index(today_str) if today_str in daily["time"] else 0
    tomorrow_str = (today + datetime.timedelta(days=1)).isoformat()
    tom_idx = daily["time"].index(tomorrow_str) if tomorrow_str in daily["time"] else 1

    daily_summary = {
        "today": {
            "high": round(daily["temperature_2m_max"][today_idx]),
            "low":  round(daily["temperature_2m_min"][today_idx]),
            "rain": daily["precipitation_sum"][today_idx],
            "code": daily["weathercode"][today_idx],
        },
        "tomorrow": {
            "high": round(daily["temperature_2m_max"][tom_idx]),
            "rain_pct": round(daily.get("precipitation_probability_max", [0,0])[tom_idx]) if "precipitation_probability_max" in daily else 0,
            "code": daily["weathercode"][tom_idx],
        }
    }
    return hour_data, daily_summary

WMO_ICONS = {
    0: "☀️", 1: "🌤", 2: "⛅", 3: "☁️",
    45: "🌫", 48: "🌫",
    51: "🌦", 53: "🌦", 55: "🌧",
    61: "🌧", 63: "🌧", 65: "🌧",
    71: "🌨", 73: "🌨", 75: "❄️",
    80: "🌦", 81: "🌧", 82: "⛈",
    95: "⛈", 96: "⛈", 99: "⛈",
}
WMO_DESC = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Foggy", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Rain showers", 82: "Heavy showers",
    95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
}

def wmo_icon(code):
    return WMO_ICONS.get(code, "🌡")
def wmo_desc(code):
    return WMO_DESC.get(code, "Mixed conditions")

# ── AI Briefing ───────────────────────────────────────────────────────────────
def generate_briefing(today, events, birthdays, hour_data, daily_summary, kids_home):
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    day_name  = today.strftime("%A")
    date_nice = today.strftime("%-d %B %Y")
    weather_today = daily_summary["today"]
    weather_desc  = wmo_desc(weather_today["code"])

    events_text = "\n".join(events) if events else "No events scheduled."
    bday_text = ""
    if birthdays:
        for b in birthdays:
            days = b["days_away"]
            timing = "TODAY" if days == 0 else f"in {days} day{'s' if days > 1 else ''}"
            bday_text += f"- {b['name']}: {b['date']} ({timing})\n"
    else:
        bday_text = "No birthdays this week."

    kids_note = f"The kids are home today (no nursery on {day_name}). Include 3 suggested activities." if kids_home else ""

    prompt = f"""Write a warm, personal morning briefing email for {YOUR_NAME}.

Date: {day_name}, {date_nice}
Location: London, UK
Weather: {weather_desc}, high {weather_today['high']}°C, low {weather_today['low']}°C
Tomorrow: {wmo_desc(daily_summary['tomorrow']['code'])}, {daily_summary['tomorrow']['high']}°C

Today's calendar:
{events_text}

Birthdays/reminders this week:
{bday_text}

{kids_note}

Write the briefing in plain text (no markdown, no asterisks). Use this structure:

SUBJECT: [warm subject line with day and date]

Good morning, {YOUR_NAME}!

[1-2 sentence warm opener referencing the weather and day]

TODAY'S SCHEDULE
[Events or note of a clear day]

{"KIDS' DAY — IDEAS FOR TODAY" + chr(10) + "[3 specific, practical activity suggestions appropriate to the weather]" if kids_home else ""}

{"BIRTHDAY ALERT" + chr(10) + "[Warm note about upcoming birthdays, emphasising urgency if < 3 days away]" if any(b['days_away'] <= 7 for b in birthdays) else ""}

DAILY INTENTION
[A grounded, genuine 2-3 sentence thought. Not a motivational cliché — something real and specific to the day.]

Have a great {day_name},
Your Morning Briefing

Keep it warm, concise, human. Under 300 words. Plain text only."""

    msg = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}]
    )
    return msg.content[0].text.strip()

# ── HTML Email Builder ────────────────────────────────────────────────────────
def build_html_email(briefing_text, hour_data, daily_summary, today, kids_home, birthdays):
    day_name  = today.strftime("%A")
    date_nice = today.strftime("%-d %B %Y")
    lines = briefing_text.split("\n")

    subject_line = next((l for l in lines if l.upper().startswith("SUBJECT:")), "")
    subject = subject_line.replace("SUBJECT:", "").replace("Subject:", "").strip()
    body_lines = [l for l in lines if not l.upper().startswith("SUBJECT:")]
    body_html = ""
    for l in body_lines:
        if l.strip() == "":
            body_html += "<br>"
        elif l.strip().isupper() and len(l.strip()) > 3:
            body_html += f'<p style="margin:20px 0 6px;font-family:sans-serif;font-size:10px;color:#999;letter-spacing:0.08em;text-transform:uppercase;">{l.strip()}</p>'
        else:
            body_html += f'<p style="margin:0 0 6px;font-family:Georgia,serif;font-size:15px;line-height:1.8;color:#222;">{l}</p>'

    # Weather chart
    weather_rows_top = "".join(
        f'<td style="font-family:sans-serif;font-size:11px;color:#aaa;text-align:center;padding-bottom:6px;width:16%">{h["label"]}</td>'
        for h in hour_data
    )
    weather_rows_icon = "".join(
        f'<td style="text-align:center;font-size:18px;padding:4px 0;">{wmo_icon(h["code"])}</td>'
        for h in hour_data
    )
    weather_rows_temp = "".join(
        f'<td style="font-family:sans-serif;font-size:12px;color:#555;text-align:center;padding-top:4px;{'font-weight:bold;color:#c8541a;' if h["temp"] == max(x["temp"] for x in hour_data) else ''}">{h["temp"]}°</td>'
        for h in hour_data
    )
    weather_rows_rain = "".join(
        f'<td style="font-family:sans-serif;font-size:11px;color:#6b9fd4;text-align:center;padding-top:2px;">{h["rain_pct"]}%</td>'
        for h in hour_data
    )

    today_w = daily_summary["today"]
    tom_w   = daily_summary["tomorrow"]

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#faf9f6;font-family:Georgia,serif;">
<div style="max-width:560px;margin:0 auto;padding:0 0 40px;">

  <div style="background:#1a1a1a;padding:28px 32px 24px;">
    <p style="margin:0;font-family:sans-serif;font-size:11px;color:#888;letter-spacing:0.08em;text-transform:uppercase;">{day_name}, {date_nice}</p>
    <h1 style="margin:8px 0 0;font-family:Georgia,serif;font-size:26px;font-weight:normal;color:#fff;">Good morning, {YOUR_NAME}</h1>
  </div>

  <div style="background:#fff;border-bottom:1px solid #ece9e2;padding:24px 32px;">
    <p style="margin:0 0 14px;font-family:sans-serif;font-size:10px;color:#999;letter-spacing:0.06em;text-transform:uppercase;">Today's weather · London</p>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
      <tr>{weather_rows_top}</tr>
      <tr>{weather_rows_icon}</tr>
      <tr>{weather_rows_temp}</tr>
      <tr>{weather_rows_rain}</tr>
    </table>
    <p style="margin:14px 0 0;font-family:sans-serif;font-size:12px;color:#888;">
      High <strong style="color:#333;">{today_w['high']}°C</strong> · Low {today_w['low']}°C · {wmo_desc(today_w['code'])}
    </p>
    <p style="margin:6px 0 0;font-family:sans-serif;font-size:11px;color:#bbb;">
      Tomorrow: {wmo_icon(tom_w['code'])} {wmo_desc(tom_w['code'])}, {tom_w['high']}°C
    </p>
  </div>

  <div style="background:#fff;border-bottom:1px solid #ece9e2;padding:24px 32px;">
    {body_html}
  </div>

  <div style="background:#1a1a1a;padding:20px 32px;">
    <p style="margin:0;font-family:sans-serif;font-size:10px;color:#555;">Your Morning Briefing · {date_nice}</p>
  </div>

</div>
</body></html>"""
    return subject, html

# ── Send Email ────────────────────────────────────────────────────────────────
def send_email(gmail, subject, html_body, plain_body):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = RECIPIENT_EMAIL
    msg["To"]      = RECIPIENT_EMAIL
    msg.attach(MIMEText(plain_body, "plain"))
    msg.attach(MIMEText(html_body,  "html"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    gmail.users().messages().send(body={"raw": raw}, userId="me").execute()
    print(f"✓ Briefing sent to {RECIPIENT_EMAIL}")

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    today = datetime.date.today()
    kids_home = today.weekday() in KIDS_HOME_DAYS

    print(f"Running briefing for {today} (kids home: {kids_home})")

    calendar, gmail = get_google_services()
    events    = get_todays_events(calendar, today)
    birthdays = get_week_birthdays(calendar, today)
    hour_data, daily_summary = get_weather(today)

    briefing_text = generate_briefing(today, events, birthdays, hour_data, daily_summary, kids_home)
    subject, html = build_html_email(briefing_text, hour_data, daily_summary, today, kids_home, birthdays)

    send_email(gmail, subject, html, briefing_text)

if __name__ == "__main__":
    main()
