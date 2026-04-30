#!/usr/bin/env python3
"""
Run this ONCE on your local machine to generate the Google token.
It will open a browser for you to log in, then save token.json.
You then paste the contents of token.json into GitHub Secrets.
"""
import json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]

flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
creds = flow.run_local_server(port=0)

token_data = json.loads(creds.to_json())
with open("token.json", "w") as f:
    json.dump(token_data, f, indent=2)

print("\n✓ token.json saved!")
print("  → Copy its contents into GitHub Secret: GOOGLE_TOKEN_JSON")
print("  → Copy credentials.json contents into GitHub Secret: GOOGLE_CREDENTIALS_JSON")
