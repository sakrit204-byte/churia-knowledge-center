"""
BRCRN Knowledge Center — Email Service
Transactional emails via Resend.com API.
All email sends are fire-and-forget (non-blocking) — failures are
logged but never surface to the user as errors.

Templates are kept inline for simplicity; move to Resend template IDs
when the volume grows.
"""

from __future__ import annotations

import asyncio

import structlog

from app.core.config import settings

log = structlog.get_logger(__name__)


def _get_resend_client():
    """Lazy import resend to avoid startup failure if key not set."""
    import resend  # noqa: PLC0415
    resend.api_key = settings.RESEND_API_KEY
    return resend


def _base_html(title: str, body_html: str) -> str:
    """Minimal government-style email template."""
    return f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="UTF-8"><title>{title}</title></head>
    <body style="font-family:Arial,sans-serif;background:#f4f6f8;padding:32px;">
      <div style="max-width:600px;margin:auto;background:#fff;border-radius:8px;overflow:hidden;">
        <div style="background:#1A2B4A;padding:24px 32px;">
          <h1 style="color:#fff;margin:0;font-size:20px;">BRCRN Knowledge Center</h1>
          <p style="color:#94A3B8;margin:4px 0 0;">Government of Nepal · Ministry of Forests and Environment</p>
        </div>
        <div style="padding:32px;">
          {body_html}
        </div>
        <div style="background:#f4f6f8;padding:16px 32px;font-size:12px;color:#94A3B8;">
          This is an automated message from the BRCRN Knowledge Center.
          Please do not reply to this email.
        </div>
      </div>
    </body>
    </html>
    """


async def _send(to: str, subject: str, html: str) -> bool:
    """Send an email. Returns True on success, False on failure."""
    if not settings.RESEND_API_KEY:
        log.warning("email_skipped_no_api_key", to=to, subject=subject)
        return False

    def _blocking_send() -> None:
        resend = _get_resend_client()
        resend.Emails.send({
            "from": f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
            "to": [to],
            "subject": subject,
            "html": html,
        })

    try:
        # The resend client is synchronous — run it in a worker thread so a slow
        # or failing send never blocks the event loop (or the caller's request).
        await asyncio.to_thread(_blocking_send)
        log.info("email_sent", to=to, subject=subject)
        return True
    except Exception as exc:
        log.error("email_send_failed", to=to, subject=subject, error=str(exc))
        return False


# ── Email Templates ───────────────────────────────────────────────────────────

async def send_welcome_email(email: str, full_name: str) -> None:
    body = f"""
    <h2 style="color:#1A2B4A;">Welcome, {full_name}!</h2>
    <p>Your publisher account has been created on the BRCRN Interactive Knowledge Center.</p>
    <p>Please check your inbox for an email verification link. You will need to verify
    your email address before submitting content for review.</p>
    <p>Once verified, you can log in at:
      <a href="https://knowledge.brcrn.gov.np" style="color:#2E6B3E;">knowledge.brcrn.gov.np</a>
    </p>
    <p style="color:#64748b;font-size:14px;">
      If you did not create this account, please contact
      <a href="mailto:support@brcrn.gov.np">support@brcrn.gov.np</a> immediately.
    </p>
    """
    await _send(
        to=email,
        subject="Welcome to the BRCRN Knowledge Center — Please Verify Your Email",
        html=_base_html("Welcome", body),
    )


async def notify_reviewers_new_submission(
    reviewer_emails: list[str],
    content_title: str,
    content_id: str,
    submitter_name: str,
) -> None:
    body = f"""
    <h2 style="color:#1A2B4A;">New Submission Awaiting Review</h2>
    <p>A new content item has been submitted and requires your review.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:8px;font-weight:bold;width:140px;">Title</td>
          <td style="padding:8px;">{content_title}</td></tr>
      <tr style="background:#f4f6f8;"><td style="padding:8px;font-weight:bold;">Submitted by</td>
          <td style="padding:8px;">{submitter_name}</td></tr>
    </table>
    <p>
      <a href="https://knowledge.brcrn.gov.np/admin/review/{content_id}"
         style="background:#2E6B3E;color:#fff;padding:12px 24px;text-decoration:none;border-radius:6px;display:inline-block;">
        Review Now
      </a>
    </p>
    <p style="color:#64748b;font-size:13px;">
      All three reviewers must approve for the content to be published.
      One rejection will immediately reject the submission.
    </p>
    """
    html = _base_html("New Review Request", body)
    for email in reviewer_emails:
        await _send(
            to=email,
            subject=f"[BRCRN Review] New submission: {content_title[:60]}",
            html=html,
        )


async def notify_publisher_review_decision(
    publisher_email: str,
    content_title: str,
    decision: str,
    comments: str | None,
) -> None:
    decision_color = {
        "approved": "#2E6B3E",
        "rejected": "#C0392B",
        "revision_requested": "#E67E22",
        "published": "#1B7A6E",
    }.get(decision, "#1A2B4A")

    comments_block = ""
    if comments:
        comments_block = f"""
        <div style="background:#f4f6f8;border-left:4px solid {decision_color};padding:12px 16px;margin:16px 0;">
          <p style="margin:0;font-weight:bold;">Reviewer Comments:</p>
          <p style="margin:8px 0 0;">{comments}</p>
        </div>
        """

    body = f"""
    <h2 style="color:#1A2B4A;">Review Decision: {decision.replace("_", " ").title()}</h2>
    <p>A decision has been made on your submission <strong>"{content_title}"</strong>.</p>
    <p style="color:{decision_color};font-weight:bold;font-size:18px;">
      Status: {decision.replace("_", " ").upper()}
    </p>
    {comments_block}
    <p>
      <a href="https://knowledge.brcrn.gov.np/publisher/submissions"
         style="background:#1A2B4A;color:#fff;padding:12px 24px;text-decoration:none;border-radius:6px;display:inline-block;">
        View Your Submissions
      </a>
    </p>
    """
    await _send(
        to=publisher_email,
        subject=f"[BRCRN] Your submission decision: {decision.replace('_', ' ').title()} — {content_title[:50]}",
        html=_base_html("Review Decision", body),
    )


async def notify_bypass_used(
    recipient_emails: list[str],
    content_title: str,
    content_id: str,
    operator_name: str,
    reason: str,
) -> None:
    body = f"""
    <h2 style="color:#C0392B;">⚠️ Review Bypass Activated</h2>
    <p>An operator has used the emergency review bypass to publish content without full reviewer consensus.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:8px;font-weight:bold;width:140px;">Content</td>
          <td style="padding:8px;">{content_title}</td></tr>
      <tr style="background:#f4f6f8;"><td style="padding:8px;font-weight:bold;">Activated by</td>
          <td style="padding:8px;">{operator_name}</td></tr>
      <tr><td style="padding:8px;font-weight:bold;">Reason</td>
          <td style="padding:8px;">{reason}</td></tr>
    </table>
    <p>This event has been recorded in the immutable audit log.</p>
    <p>
      <a href="https://knowledge.brcrn.gov.np/admin/audit-logs"
         style="background:#C0392B;color:#fff;padding:12px 24px;text-decoration:none;border-radius:6px;display:inline-block;">
        View Audit Log
      </a>
    </p>
    """
    html = _base_html("Bypass Alert", body)
    for email in recipient_emails:
        await _send(
            to=email,
            subject=f"[BRCRN ALERT] Review bypass used: {content_title[:50]}",
            html=html,
        )
