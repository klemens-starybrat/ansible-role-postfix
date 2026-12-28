# SPDX-License-Identifier: BSD-3-Clause
"""Usage: smtp_auth.py PORT USER PASSWORD MECHANISM EXPECTED_SMTP_CODE

After a successful login also checks that relaying is allowed.
"""
import smtplib
import ssl
import sys

port, user, password, mechanism, expected = sys.argv[1:]

smtp = smtplib.SMTP("127.0.0.1", int(port), timeout=15)
smtp.ehlo()
if "auth" in smtp.esmtp_features:
    sys.exit("AUTH is offered without TLS")
smtp.starttls(context=ssl._create_unverified_context())
smtp.ehlo()
smtp.user, smtp.password = user, password
try:
    code, _ = smtp.auth(mechanism, getattr(smtp, "auth_" + mechanism.lower()))
except smtplib.SMTPAuthenticationError as error:
    code = error.smtp_code
if code != int(expected):
    sys.exit(f"{user} {mechanism}: got {code}, expected {expected}")
if code == 235:
    smtp.mail("alice@example.com")
    code, message = smtp.rcpt("someone@example.com")
    if code != 250:
        sys.exit(f"Relaying after login: got {code} {message}")
