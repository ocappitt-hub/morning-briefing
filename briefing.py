#!/usr/bin/env python3
"""
Morning Briefing — sends a daily personalised email via Gmail.
Runs via GitHub Actions at 6am London time.
"""

import os, json, base64, datetime, requests, random, re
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
LAT, LON        = 51.5074, -0.1278

KIDS_HOME_DAYS  = {2, 4}  # Wednesday=2, Friday=4

KIDS_ACTIVITIES = [
    "Visit a local playground while the weather holds",
    "Bake something together — banana muffins or simple biscuits",
    "Soft play if you need a contained, high-energy option",
    "A nature walk with a simple scavenger hunt list",
    "Messy play at home — paint, playdough, or water play in the garden",
    "Visit a free museum (Natural History, Science Museum, V&A are all great)",
    "Den building indoors with cushions and blankets",
    "Bubble play in the garden or bathroom",
    "Visit a city farm nearby",
    "Story time at the local library followed by a park run",
]

# ── Mob Recipes (verified slugs from mob.co.uk) ───────────────────────────────
MOB_RECIPES = [
    {"title": "Curried Coconut Chicken & Rice", "slug": "curried-coconut-chicken-rice"},
    {"title": "Sausage Gochujang Rigatoni", "slug": "sausage-gochujang-rigatoni"},
    {"title": "The Ultimate Lasagne", "slug": "the-ultimate-lasagne"},
    {"title": "Honey Harissa Carrots With Whipped Feta", "slug": "honey-harissa-carrots-with-whipped-feta"},
    {"title": "Creamy Halloumi Curry", "slug": "creamy-halloumi-curry"},
    {"title": "Halloumi Peanut Curry", "slug": "halloumi-peanut-curry"},
    {"title": "Birria Tacos", "slug": "birria-tacos"},
    {"title": "Crispy Chilli Tofu", "slug": "crispy-chilli-tofu"},
    {"title": "Gnocchi With Smashed Peas", "slug": "gnocchi-with-smashed-peas"},
    {"title": "Rasta Pasta", "slug": "rasta-pasta"},
    {"title": "Marry Me Chicken", "slug": "marry-me-chicken"},
    {"title": "Butter Chicken", "slug": "butter-chicken"},
    {"title": "Chicken Tikka Masala", "slug": "chicken-tikka-masala"},
    {"title": "Pad Thai", "slug": "pad-thai"},
    {"title": "Carbonara", "slug": "carbonara"},
    {"title": "Thai Green Curry", "slug": "thai-green-curry"},
    {"title": "Chicken Fajitas", "slug": "chicken-fajitas"},
    {"title": "Beef Bolognese", "slug": "beef-bolognese"},
    {"title": "Baked Feta Pasta", "slug": "baked-feta-pasta"},
    {"title": "Chicken Katsu Curry", "slug": "chicken-katsu-curry"},
    {"title": "Shakshuka", "slug": "shakshuka"},
    {"title": "Chickpea Curry", "slug": "chickpea-curry"},
    {"title": "Mushroom Risotto", "slug": "mushroom-risotto"},
    {"title": "Aubergine Parmigiana", "slug": "aubergine-parmigiana"},
    {"title": "Thai Basil Chicken", "slug": "thai-basil-chicken"},
    {"title": "Chicken Gyros", "slug": "chicken-gyros"},
    {"title": "Pork Belly Ramen", "slug": "pork-belly-ramen"},
    {"title": "Smoky Chorizo Pasta", "slug": "smoky-chorizo-pasta"},
    {"title": "Sausage and Bean Casserole", "slug": "sausage-and-bean-casserole"},
    {"title": "Chicken Shawarma", "slug": "chicken-shawarma"},
    {"title": "Vegetable Tagine", "slug": "vegetable-tagine"},
    {"title": "Chicken and Chorizo Stew", "slug": "chicken-and-chorizo-stew"},
    {"title": "Sweet Potato Curry", "slug": "sweet-potato-curry"},
    {"title": "Sticky Teriyaki Chicken", "slug": "sticky-teriyaki-chicken"},
    {"title": "Miso Salmon", "slug": "miso-salmon"},
    {"title": "Prawn Linguine", "slug": "prawn-linguine"},
    {"title": "Lamb Kofta", "slug": "lamb-kofta"},
    {"title": "Fish Tacos", "slug": "fish-tacos"},
    {"title": "Pulled Pork", "slug": "pulled-pork"},
    {"title": "Smash Burgers", "slug": "smash-burgers"},
    {"title": "Bang Bang Chicken", "slug": "bang-bang-chicken"},
    {"title": "Korean Fried Chicken", "slug": "korean-fried-chicken"},
    {"title": "Beef Stir Fry", "slug": "beef-stir-fry"},
    {"title": "Salmon Fish Cakes", "slug": "salmon-fish-cakes"},
    {"title": "Creamy Mushroom Pasta", "slug": "creamy-mushroom-pasta"},
    {"title": "Pea and Mint Risotto", "slug": "pea-and-mint-risotto"},
    {"title": "Sticky Soy Salmon", "slug": "sticky-soy-salmon"},
    {"title": "Roast Chicken Traybake", "slug": "roast-chicken-traybake"},
    {"title": "Ginger and Sesame Noodles", "slug": "ginger-and-sesame-noodles"},
    {"title": "Roasted Red Pepper Soup", "slug": "roasted-red-pepper-soup"},
    {"title": "Beef Tacos", "slug": "beef-tacos"},
    {"title": "Lemon Herb Salmon", "slug": "lemon-herb-salmon"},
    {"title": "Pea and Ricotta Pasta", "slug": "pea-and-ricotta-pasta"},
    {"title": "Smoked Salmon Pasta", "slug": "smoked-salmon-pasta"},
    {"title": "Prawn Fried Rice", "slug": "prawn-fried-rice"},
    {"title": "Honey Garlic Chicken", "slug": "honey-garlic-chicken"},
    {"title": "Black Bean Tacos", "slug": "black-bean-tacos"},
    {"title": "Vegetable Ramen", "slug": "vegetable-ramen"},
    {"title": "Harissa Lamb Flatbreads", "slug": "harissa-lamb-flatbreads"},
    {"title": "Courgette and Feta Fritters", "slug": "courgette-and-feta-fritters"},
    {"title": "Creamy Leek and Potato Soup", "slug": "creamy-leek-and-potato-soup"},
    {"title": "Lamb Biryani", "slug": "lamb-biryani"},
    {"title": "Beef Rendang", "slug": "beef-rendang"},
    {"title": "Chicken Pho", "slug": "chicken-pho"},
]

def get_mob_recipe(today):
    """Pick a Mob recipe from the curated list, rotating daily."""
    day_number = (today - datetime.date(2026, 1, 1)).days
    recipe = MOB_RECIPES[day_number % len(MOB_RECIPES)]
    return {
        "title": recipe["title"],
        "url": f"https://www.mob.co.uk/recipes/{recipe['slug']}",
        "image_url": None,  # No scraping needed — link goes direct to Mob
        "description": "",
    }

# ── Google Auth ───────────────────────────────────────────────────────────────
def get_google_services():
    token_json = os.environ["GOOGLE_TOKEN_JSON"]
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
        calendarId="primary", timeMin=start, timeMax=end,
        singleEvents=True, orderBy="startTime", timeZone=TIMEZONE,
    ).execute()
    out = []
    for e in result.get("items", []):
        s = e["start"].get("dateTime", e["start"].get("date", ""))
        t = datetime.datetime.fromisoformat(s).strftime("%-I:%M %p") if "T" in s else "All day"
        out.append(f"{t} — {e.get('summary', 'Untitled')}")
    return out

def get_week_birthdays(calendar, today):
    week_end = today + datetime.timedelta(days=7)
    result = calendar.events().list(
        calendarId="primary",
        timeMin=today.isoformat() + "T00:00:00+01:00",
        timeMax=week_end.isoformat() + "T23:59:59+01:00",
        singleEvents=True, eventTypes=["birthday"], timeZone=TIMEZONE,
    ).execute()
    out = []
    for e in result.get("items", []):
        date_str = e["start"].get("date", "")
        if date_str:
            bday = datetime.date.fromisoformat(date_str)
            days_away = (bday - today).days
            out.append({"name": e.get("summary", "Someone"), "date": bday.strftime("%-d %B"), "days_away": days_away})
    return out

# ── Weather ───────────────────────────────────────────────────────────────────
WMO_ICONS = {0:"☀️",1:"🌤",2:"⛅",3:"☁️",45:"🌫",48:"🌫",51:"🌦",53:"🌦",55:"🌧",
             61:"🌧",63:"🌧",65:"🌧",71:"🌨",73:"🌨",75:"❄️",80:"🌦",81:"🌧",82:"⛈",95:"⛈",96:"⛈",99:"⛈"}
WMO_DESC  = {0:"Clear sky",1:"Mainly clear",2:"Partly cloudy",3:"Overcast",45:"Foggy",
             51:"Light drizzle",53:"Drizzle",55:"Heavy drizzle",61:"Light rain",63:"Rain",
             65:"Heavy rain",71:"Light snow",73:"Snow",75:"Heavy snow",
             80:"Rain showers",81:"Rain showers",82:"Heavy showers",95:"Thunderstorm",96:"Thunderstorm",99:"Thunderstorm"}

def wmo_icon(c): return WMO_ICONS.get(c, "🌡")
def wmo_desc(c): return WMO_DESC.get(c, "Mixed conditions")

def get_weather(today):
    r = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": LAT, "longitude": LON,
        "hourly": "temperature_2m,precipitation_probability,weathercode",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weathercode",
        "timezone": TIMEZONE, "forecast_days": 3, "temperature_unit": "celsius",
    }, timeout=10)
    r.raise_for_status()
    data = r.json()
    today_str = today.isoformat()
    hourly = data["hourly"]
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
    daily = data["daily"]
    today_idx = daily["time"].index(today_str) if today_str in daily["time"] else 0
    tomorrow_str = (today + datetime.timedelta(days=1)).isoformat()
    tom_idx = daily["time"].index(tomorrow_str) if tomorrow_str in daily["time"] else 1
    daily_summary = {
        "today":    {"high": round(daily["temperature_2m_max"][today_idx]), "low": round(daily["temperature_2m_min"][today_idx]), "code": daily["weathercode"][today_idx]},
        "tomorrow": {"high": round(daily["temperature_2m_max"][tom_idx]),  "code": daily["weathercode"][tom_idx]},
    }
    return hour_data, daily_summary

# ── AI Briefing ───────────────────────────────────────────────────────────────
def generate_briefing(today, events, birthdays, hour_data, daily_summary, kids_home, mob_recipe):
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    day_name  = today.strftime("%A")
    date_nice = today.strftime("%-d %B %Y")
    events_text = "\n".join(events) if events else "No events scheduled."
    bday_text = ""
    if birthdays:
        for b in birthdays:
            timing = "TODAY" if b["days_away"] == 0 else f"in {b['days_away']} day{'s' if b['days_away'] > 1 else ''}"
            bday_text += f"- {b['name']}: {b['date']} ({timing})\n"
    else:
        bday_text = "No birthdays this week."
    kids_note = f"The kids are home today (no nursery on {day_name}). Include 3 activity suggestions appropriate to the weather." if kids_home else ""

    prompt = f"""Write a warm morning briefing email for {YOUR_NAME}.

Date: {day_name}, {date_nice} · London, UK
Weather: {wmo_desc(daily_summary['today']['code'])}, {daily_summary['today']['high']}°C high / {daily_summary['today']['low']}°C low

Calendar today:
{events_text}

Birthdays this week:
{bday_text}

{kids_note}

Today's Mob recipe suggestion: {mob_recipe['title']}. Mention it warmly in 1 sentence — say something like "Tonight's dinner sorted:" and name it. Don't include the URL in the text, it will be shown as a button.

Structure:
SUBJECT: [warm subject line with day + date]

Good morning, {YOUR_NAME}!

[1-2 sentence warm opener referencing the weather and day]

TODAY'S SCHEDULE
[Events, or a warm note about a clear day]

{"KIDS HOME TODAY" + chr(10) + "[3 specific activity ideas suited to the weather]" if kids_home else ""}

{"BIRTHDAY ALERT" + chr(10) + "[Warm urgent note if < 3 days, gentle heads-up if further away]" if birthdays else ""}

RECIPE OF THE DAY
[1 warm sentence mentioning the recipe name]

DAILY INTENTION
[2-3 grounded, genuine sentences. Not a motivational cliché — something real.]

Have a great {day_name},
Your Morning Briefing

Plain text only. No asterisks. No markdown symbols. Under 300 words."""

    msg = client.messages.create(
        model="claude-opus-4-5", max_tokens=800,
        messages=[{"role": "user", "content": prompt}]
    )
    return msg.content[0].text.strip()

# ── HTML Builder ──────────────────────────────────────────────────────────────
def build_html_email(briefing_text, hour_data, daily_summary, today, mob_recipe):
    day_name  = today.strftime("%A")
    date_nice = today.strftime("%-d %B %Y")
    lines     = briefing_text.split("\n")

    subj_line = next((l for l in lines if l.upper().startswith("SUBJECT:")), "")
    subject   = f"{day_name} Morning Briefing ☀️"

    body_lines = [l for l in lines if not l.upper().startswith("SUBJECT:")]
    body_html  = ""
    for l in body_lines:
        stripped = l.strip()
        if stripped == "":
            body_html += "<br>"
        elif stripped.isupper() and len(stripped) > 3:
            body_html += f'<p style="margin:20px 0 6px;font-family:sans-serif;font-size:10px;color:#999;letter-spacing:0.08em;text-transform:uppercase;">{stripped}</p>'
        else:
            body_html += f'<p style="margin:0 0 5px;font-family:Georgia,serif;font-size:15px;line-height:1.8;color:#222;">{l}</p>'

    # Weather chart rows
    th = "".join(f'<td style="font-family:sans-serif;font-size:11px;color:#aaa;text-align:center;padding-bottom:6px;width:16%">{h["label"]}</td>' for h in hour_data)
    ti = "".join(f'<td style="text-align:center;font-size:18px;padding:4px 0;">{wmo_icon(h["code"])}</td>' for h in hour_data)
    max_t = max((h["temp"] for h in hour_data), default=0)
    tt = "".join(f'<td style="font-family:sans-serif;font-size:12px;{"font-weight:bold;color:#c8541a;" if h["temp"]==max_t else "color:#555;"}text-align:center;padding-top:4px;">{h["temp"]}°</td>' for h in hour_data)
    tr = "".join(f'<td style="font-family:sans-serif;font-size:11px;color:#6b9fd4;text-align:center;padding-top:2px;">{h["rain_pct"]}%</td>' for h in hour_data)

    tw = daily_summary["today"]
    tm = daily_summary["tomorrow"]

    # Mob recipe card — clean card with button link, no image scraping needed
    mob_card = ""
    if mob_recipe:
        mob_card = f"""
  <div style="background:#f5f0e8;border-bottom:1px solid #ece9e2;padding:24px 32px;">
    <p style="margin:0 0 4px;font-family:sans-serif;font-size:10px;color:#999;letter-spacing:0.06em;text-transform:uppercase;">Recipe of the day · Mob</p>
    <p style="margin:0 0 14px;font-family:Georgia,serif;font-size:20px;color:#1a1a1a;">{mob_recipe['title']}</p>
    <a href="{mob_recipe['url']}" style="display:inline-block;padding:10px 20px;background:#1a1a1a;color:#fff;font-family:sans-serif;font-size:13px;font-weight:500;text-decoration:none;border-radius:4px;">View recipe on Mob →</a>
  </div>"""

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#faf9f6;">
<div style="max-width:560px;margin:0 auto;padding:0 0 40px;">

  <div style="background:#1a1a1a;padding:28px 32px 24px;">
    <p style="margin:0;font-family:sans-serif;font-size:11px;color:#888;letter-spacing:0.08em;text-transform:uppercase;">{day_name}, {date_nice}</p>
    <h1 style="margin:8px 0 0;font-family:Georgia,serif;font-size:26px;font-weight:normal;color:#fff;">Good morning, {YOUR_NAME}</h1>
  </div>

  <div style="background:#fff;border-bottom:1px solid #ece9e2;padding:24px 32px;">
    <p style="margin:0 0 14px;font-family:sans-serif;font-size:10px;color:#999;letter-spacing:0.06em;text-transform:uppercase;">Today's weather · London</p>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
      <tr>{th}</tr><tr>{ti}</tr><tr>{tt}</tr><tr>{tr}</tr>
    </table>
    <p style="margin:14px 0 0;font-family:sans-serif;font-size:12px;color:#888;">High <strong style="color:#333;">{tw['high']}°C</strong> · Low {tw['low']}°C · {wmo_desc(tw['code'])}</p>
    <p style="margin:6px 0 0;font-family:sans-serif;font-size:11px;color:#bbb;">Tomorrow: {wmo_icon(tm['code'])} {wmo_desc(tm['code'])}, {tm['high']}°C</p>
  </div>

  <div style="background:#fff;border-bottom:1px solid #ece9e2;padding:24px 32px;">
    {body_html}
  </div>

  {mob_card}

  <div style="background:#1a1a1a;padding:20px 32px;">
    <p style="margin:0;font-family:sans-serif;font-size:10px;color:#555;">Your Morning Briefing · {date_nice}</p>
  </div>

</div>
</body></html>"""
    return subject, html

# ── Send ──────────────────────────────────────────────────────────────────────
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
    today     = datetime.date.today()
    kids_home = today.weekday() in KIDS_HOME_DAYS
    print(f"Running briefing for {today} (kids home: {kids_home})")

    calendar, gmail = get_google_services()
    events         = get_todays_events(calendar, today)
    birthdays      = get_week_birthdays(calendar, today)
    hour_data, daily_summary = get_weather(today)
    mob_recipe     = get_mob_recipe(today)

    print(f"✓ Mob recipe: {mob_recipe['title']}")

    briefing_text = generate_briefing(today, events, birthdays, hour_data, daily_summary, kids_home, mob_recipe)
    subject, html = build_html_email(briefing_text, hour_data, daily_summary, today, mob_recipe)
    send_email(gmail, subject, html, briefing_text)

if __name__ == "__main__":
    main()
