"""Email the user the password of his code editor or file manager, at his work email (WORK_EMAIL in
profile.env), which the agents never read. Run by tunnel.sh along with the link. Usage: send_password.py editor|files
"""
import email.message
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

LOGINS = {"editor": ("code editor", "CODE_SERVER_PASSWORD", False), "files": ("file manager", "FILE_BROWSER_PASSWORD", True)}  # label, password key, whether the login also asks for his NAME

if len(sys.argv) != 2 or sys.argv[1] not in LOGINS:
    raise SystemExit("usage: send_password.py editor|files")
label, key, named = LOGINS[sys.argv[1]]
profile = common.profile()
msg = email.message.EmailMessage()
msg["From"], msg["To"] = common.me(), profile["WORK_EMAIL"]
msg["Subject"] = f"Your {label}'s password"
msg.set_content((f"User name: {profile['NAME']}\n" if named else "") + f"Password: {profile[key]}\n")
common.send_email(msg)
print(f"{label} password sent to the work email")
