"""
SMTP Connection Test Script
Tests email configuration before sending campaigns
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Email configuration (from your .env)
MAIL_SERVER = 'smtp.gmail.com'
MAIL_PORT = 587
MAIL_USERNAME = 'yanlizenginar@gmail.com'
MAIL_PASSWORD = 'njgl mpyt fxeh jxho'  # Or use app password if 2FA enabled

def test_smtp_connection():
    """Test SMTP connection and authentication"""
    print("=" * 60)
    print("TESTING SMTP CONNECTION")
    print("=" * 60)
    
    try:
        print(f"\n1. Connecting to {MAIL_SERVER}:{MAIL_PORT}...")
        server = smtplib.SMTP(MAIL_SERVER, MAIL_PORT)
        print("   ✓ Connection established")
        
        print("\n2. Starting TLS encryption...")
        server.starttls()
        print("   ✓ TLS started")
        
        print(f"\n3. Logging in as {MAIL_USERNAME}...")
        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        print("   ✓ Authentication successful")
        
        print("\n4. Sending test email...")
        
        # Create test email
        msg = MIMEMultipart()
        msg['From'] = MAIL_USERNAME
        msg['To'] = MAIL_USERNAME  # Send to yourself
        msg['Subject'] = "NexusCRM - SMTP Test Email"
        
        body = """
        <html>
        <body>
            <h2>SMTP Test Successful!</h2>
            <p>If you receive this email, your NexusCRM email configuration is working correctly.</p>
            <p><strong>Configuration:</strong></p>
            <ul>
                <li>Server: smtp.gmail.com</li>
                <li>Port: 587</li>
                <li>TLS: Enabled</li>
                <li>Username: yanlizenginar@gmail.com</li>
            </ul>
            <p>You can now start sending campaigns from NexusCRM!</p>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(body, 'html'))
        
        # Send email
        server.send_message(msg)
        print("   ✓ Test email sent successfully")
        
        print("\n5. Closing connection...")
        server.quit()
        print("   ✓ Connection closed")
        
        print("\n" + "=" * 60)
        print("SUCCESS! Email configuration is working correctly.")
        print("=" * 60)
        print(f"\nCheck your inbox: {MAIL_USERNAME}")
        print("The test email should arrive within a few seconds.")
        print("\nYou can now start campaigns from NexusCRM!")
        
        return True
        
    except smtplib.SMTPAuthenticationError:
        print("\n" + "=" * 60)
        print("ERROR: Authentication Failed")
        print("=" * 60)
        print("\nPossible solutions:")
        print("1. Enable 2-Step Verification on Google Account")
        print("2. Create App Password:")
        print("   - Go to: https://myaccount.google.com/apppasswords")
        print("   - Select 'Mail' and 'Other (Custom name)'")
        print("   - Name it 'NexusCRM'")
        print("   - Copy the 16-character password")
        print("   - Update MAIL_PASSWORD in .env file")
        print("\n3. Or enable 'Less secure app access' (not recommended)")
        return False
        
    except smtplib.SMTPException as e:
        print("\n" + "=" * 60)
        print(f"ERROR: SMTP Error - {str(e)}")
        print("=" * 60)
        print("\nCheck:")
        print("- Mail server: smtp.gmail.com")
        print("- Port: 587")
        print("- TLS: enabled")
        return False
        
    except Exception as e:
        print("\n" + "=" * 60)
        print(f"ERROR: {str(e)}")
        print("=" * 60)
        return False


if __name__ == '__main__':
    print("""
    ╔════════════════════════════════════════════════════════╗
    ║          NexusCRM SMTP Connection Test                ║
    ║                                                        ║
    ║  This script will test your email configuration       ║
    ║  and send a test email to verify everything works.    ║
    ╚════════════════════════════════════════════════════════╝
    """)
    
    test_smtp_connection()
