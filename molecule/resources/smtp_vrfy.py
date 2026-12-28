# SPDX-License-Identifier: BSD-3-Clause
"""Usage: smtp_vrfy.py enabled|disabled"""
import smtplib
import sys

smtp = smtplib.SMTP("127.0.0.1", 25, timeout=15)
code, message = smtp.ehlo()
if code != 250:
    sys.exit(f"EHLO: got {code} {message}")
# 502 means that the command is disabled.
code, message = smtp.verify("root")
if (code == 502) != (sys.argv[1] == "disabled"):
    sys.exit(f"VRFY should be {sys.argv[1]}: got {code} {message}")
