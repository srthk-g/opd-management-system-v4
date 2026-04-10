#!/usr/bin/env python3
"""
Test script to verify email configuration
Run this after setting your email credentials
"""

import os
from app import app, mail
from flask_mail import Message

def test_email_config():
    print("Testing email configuration...")

    # Check environment variables
    username = os.environ.get('MAIL_USERNAME')
    password = os.environ.get('MAIL_PASSWORD')

    print(f"MAIL_USERNAME: {username}")
    print(f"MAIL_PASSWORD: {'*' * len(password) if password else None}")

    if not username or not password or username == 'your-email@gmail.com':
        print("❌ Email credentials not properly configured!")
        print("Please set MAIL_USERNAME and MAIL_PASSWORD environment variables.")
        return False

    # Test email sending
    try:
        with app.app_context():
            msg = Message(
                'Test Email from OPD System',
                sender=username,
                recipients=[username]  # Send to yourself
            )
            msg.body = "This is a test email from your OPD Management System.\n\nEmail reminders are now working!"

            mail.send(msg)
            print("✅ Test email sent successfully!")
            return True

    except Exception as e:
        print(f"❌ Email test failed: {e}")
        return False

if __name__ == "__main__":
    test_email_config()