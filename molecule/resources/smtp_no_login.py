# SPDX-License-Identifier: BSD-3-Clause
"""Checks that port 25 doesn't offer logins, and port 587 doesn't relay without one."""
import smtplib
import ssl
import sys

for port in 25, 587:
    smtp = smtplib.SMTP("127.0.0.1", port, timeout=15)
    smtp.starttls(context=ssl._create_unverified_context())
    smtp.ehlo()
    if ("auth" in smtp.esmtp_features) != (port == 587):
        sys.exit(f"Port {port}: unexpected extensions {smtp.esmtp_features}")
smtp.mail("alice@example.com")
code, message = smtp.rcpt("someone@example.com")
if code != 554:
    sys.exit(f"Port 587 without login: got {code} {message}, expected 554")
