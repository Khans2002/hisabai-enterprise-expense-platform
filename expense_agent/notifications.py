import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime

NOTIF_LOG_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "artifacts",
    "email_notifications.log"
)

def _log_notification_locally(recipient: str, subject: str, html_body: str):
    """Appends the formatted email notification to a local log file for validation."""
    dir_name = os.path.dirname(NOTIF_LOG_FILE)
    if not os.path.exists(dir_name):
        os.makedirs(dir_name, exist_ok=True)
        
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    divider = "=" * 80
    
    log_content = (
        f"\n{divider}\n"
        f"TIMESTAMP: {timestamp}\n"
        f"TO: {recipient}\n"
        f"SUBJECT: {subject}\n"
        f"{divider}\n"
        f"{html_body}\n"
        f"{divider}\n"
    )
    
    with open(NOTIF_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_content)
        
    # Also log to stdout
    print(f"[MOCK EMAIL] Sent email to {recipient} | Subject: {subject}", flush=True)

def send_notification(recipient: str, subject: str, html_body: str):
    """Sends an HTML email notification using SMTP or falls back to local logging."""
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = os.getenv("SMTP_PORT")
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", "no-reply@enterprise-expense.com")
    
    # If SMTP is not fully configured, log it locally (default behavior for sandbox/testing)
    if not (smtp_host and smtp_port):
        _log_notification_locally(recipient, subject, html_body)
        return
        
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = smtp_from
        msg["To"] = recipient
        
        # Plain text fallback
        text_body = f"Expense Notification: {subject}\nPlease log in to the dashboard to view details."
        msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))
        
        port = int(smtp_port)
        if port == 465:
            server = smtplib.SMTP_SSL(smtp_host, port)
        else:
            server = smtplib.SMTP(smtp_host, port)
            if port == 587:
                server.starttls()
                
        if smtp_username and smtp_password:
            server.login(smtp_username, smtp_password)
            
        server.sendmail(smtp_from, [recipient], msg.as_string())
        server.quit()
        print(f"[SMTP EMAIL] Sent email successfully to {recipient} | Subject: {subject}", flush=True)
    except Exception as e:
        print(f"[SMTP ERROR] Failed to send email to {recipient} via SMTP: {e}. Falling back to log.", flush=True)
        _log_notification_locally(recipient, subject, html_body)

def notify_pending_review(expense: dict, session_id: str, dashboard_url: str = "http://localhost:8080/dashboard"):
    """Sends a notification to the finance manager indicating that an expense requires review."""
    recipient = "finance-manager@company.com"
    subject = f"ACTION REQUIRED: Expense Review Needed (${expense.get('amount'):.2f} from {expense.get('submitter')})"
    
    html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <h2 style="color: #4f46e5;">Expense Pending Approval</h2>
        <p>An expense claim requires manual review and decision:</p>
        <table style="width: 100%; border-collapse: collapse; margin: 15px 0;">
          <tr style="background-color: #f9fafb;">
            <th style="padding: 10px; border: 1px solid #e5e7eb; text-align: left;">Submitter</th>
            <td style="padding: 10px; border: 1px solid #e5e7eb;">{expense.get('submitter')}</td>
          </tr>
          <tr>
            <th style="padding: 10px; border: 1px solid #e5e7eb; text-align: left;">Amount</th>
            <td style="padding: 10px; border: 1px solid #e5e7eb; font-weight: bold; color: #111827;">${expense.get('amount'):.2f} USD</td>
          </tr>
          <tr style="background-color: #f9fafb;">
            <th style="padding: 10px; border: 1px solid #e5e7eb; text-align: left;">Category</th>
            <td style="padding: 10px; border: 1px solid #e5e7eb;">{expense.get('category')}</td>
          </tr>
          <tr>
            <th style="padding: 10px; border: 1px solid #e5e7eb; text-align: left;">Description</th>
            <td style="padding: 10px; border: 1px solid #e5e7eb;">{expense.get('description')}</td>
          </tr>
          <tr style="background-color: #f9fafb;">
            <th style="padding: 10px; border: 1px solid #e5e7eb; text-align: left;">Date</th>
            <td style="padding: 10px; border: 1px solid #e5e7eb;">{expense.get('date')}</td>
          </tr>
        </table>
        <p style="margin-top: 25px;">
          <a href="{dashboard_url}" style="background-color: #4f46e5; color: white; padding: 12px 20px; text-decoration: none; border-radius: 6px; font-weight: bold;">Open Approval Dashboard</a>
        </p>
        <p style="color: #6b7280; font-size: 12px; margin-top: 30px;">This is an automated message from the Enterprise AI Expense Platform.</p>
      </body>
    </html>
    """
    send_notification(recipient, subject, html)

def notify_decision(expense: dict, status: str, message: str):
    """Notifies the submitter of the approval or rejection decision."""
    recipient = expense.get("submitter", "unknown@company.com")
    subject = f"Expense Claim {status.upper()}: ${expense.get('amount'):.2f}"
    
    color = "#10b981" if status == "approved" else "#ef4444"
    
    html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <h2 style="color: {color};">Expense Claim {status.capitalize()}</h2>
        <p>Your expense claim of <strong>${expense.get('amount'):.2f} USD</strong> submitted on {expense.get('date')} has been <strong>{status}</strong>.</p>
        <div style="background-color: #f3f4f6; border-left: 4px solid {color}; padding: 15px; margin: 15px 0; border-radius: 4px;">
          <strong>Details:</strong><br/>
          Category: {expense.get('category')}<br/>
          Description: {expense.get('description')}<br/>
          <br/>
          <strong>Platform Message:</strong><br/>
          {message}
        </div>
        <p style="color: #6b7280; font-size: 12px; margin-top: 30px;">This is an automated message from the Enterprise AI Expense Platform.</p>
      </body>
    </html>
    """
    send_notification(recipient, subject, html)
