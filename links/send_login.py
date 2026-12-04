"""Email the user the link to his code editor, file manager, LibreOffice, Obsidian, internship lists or workouts and how to log in, at his work email
(WORK_EMAIL in profile.env), which the agents never read. Run by tunnel.sh when it starts or resends the link.
Usage: send_login.py editor|files|office|obsidian|internships|workouts <link>
"""
import email.message
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import env_files  # noqa: E402
import mail  # noqa: E402

LOGINS = {"editor": ("code editor", "CODE_SERVER_PASSWORD", False), "files": ("file manager", "FILE_BROWSER_PASSWORD", True),
          "office": ("LibreOffice", "LIBREOFFICE_PASSWORD", True),
          "obsidian": ("Obsidian", "OBSIDIAN_PASSWORD", True),
          "internships": ("internship lists", "INTERNSHIPS_PASSWORD", True), "workouts": ("workouts", "WORKOUTS_PASSWORD", True)}  # label, password key, whether the login also asks for his NAME

if len(sys.argv) != 3 or sys.argv[1] not in LOGINS:
    raise SystemExit("usage: send_login.py editor|files|office|obsidian|internships|workouts <link>")
(label, key, named), link = LOGINS[sys.argv[1]], sys.argv[2]
profile = env_files.profile()
msg = email.message.EmailMessage()
msg["From"], msg["To"] = mail.me(), profile["WORK_EMAIL"]
msg["Subject"] = f"Your {label}: link and login"
msg.set_content(f"Link: {link} (up until it's stopped or the VM restarts)\n"
                + (f"User name: {profile['NAME']}\n" if named else "") + f"Password: {profile[key]}\n")
mail.send_email(msg)
print(f"{label} link and login sent to the work email")
