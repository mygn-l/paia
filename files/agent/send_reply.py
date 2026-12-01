"""Send a reply to one of the user's emails from his Gmail, in the email's thread,
to its sender (its Reply-To if it has one). Only once the user has approved the exact reply.
Gmail keeps it in his Sent folder. Usage: send_reply.py <email id> "reply"
"""
import email.message
import email.utils
import smtplib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

if len(sys.argv) != 3:
    raise SystemExit('usage: send_reply.py <email id> "reply"')
email_id, reply = sys.argv[1], sys.argv[2]
original = common.read_json(common.EMAILS_LIST / f"{email_id}.json", None)
if original is None:
    raise SystemExit(f"no email {email_id} in {common.EMAILS_LIST}")

msg = email.message.EmailMessage()
msg["From"] = common.me()
msg["To"] = original["reply_to"] or original["from"]
subject = original["subject"]
msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
if original["message_id"]:  # keeps the reply in the email's thread
    msg["In-Reply-To"] = original["message_id"]
    msg["References"] = f"{original['references']} {original['message_id']}".strip()
msg["Date"] = email.utils.formatdate(localtime=True)
msg["Message-ID"] = email.utils.make_msgid()
msg[common.AGENT_HEADER] = "reply"
msg.set_content(reply)

with smtplib.SMTP_SSL(common.SMTP_HOST, common.SMTP_PORT, timeout=common.MAIL_TIMEOUT) as smtp:
    smtp.login(common.me(), common.app_password())
    smtp.send_message(msg)
print(f"reply sent to {msg['To']}")
