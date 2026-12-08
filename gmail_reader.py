import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

def authenticate_gmail():
    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open("token.json", "w") as token:
            token.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)

def get_header(headers, name):
    for header in headers:
        if header["name"].lower() == name.lower():
            return header["value"]
    return "Not available"

def read_unread_emails(service):
    results = service.users().messages().list(
        userId="me",
        q="is:unread",
        maxResults=10
    ).execute()

    messages = results.get("messages", [])

    if not messages:
        print("No unread emails found.")
        return

    print(f"\nFound {len(messages)} unread emails.")

    for index, message in enumerate(messages, 1):
        email = service.users().messages().get(
            userId="me",
            id=message["id"],
            format="metadata",
            metadataHeaders=["From", "Subject", "Date"]
        ).execute()

        headers = email.get("payload", {}).get("headers", [])

        print(f"\nEMAIL {index}")
        print("From:", get_header(headers, "From"))
        print("Subject:", get_header(headers, "Subject"))
        print("Date:", get_header(headers, "Date"))
        print("Preview:", email.get("snippet", ""))

if __name__ == "__main__":
    try:
        print("Connecting to Gmail...")
        service = authenticate_gmail()
        print("Gmail authentication successful!")
        read_unread_emails(service)
    except Exception as error:
        print("Error:", error)
