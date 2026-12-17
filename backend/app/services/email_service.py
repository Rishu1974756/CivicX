from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid
import html
import logging
import re
import smtplib
from typing import Any, Callable, Dict, Optional, Tuple
import uuid

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.database.models import LocationInfo
from app.services.gmail_service import GMAIL_SEND_SCOPE, GmailService
from app.services.gps_service import build_map_links

logger = logging.getLogger(__name__)

_HEADER_CTL_RE = re.compile(r"[\r\n\x00]+")


def sanitize_header_value(value: object, max_len: int = 240) -> str:
    """Strip CR/LF/NUL characters to prevent SMTP/MIME email header injection."""
    cleaned = _HEADER_CTL_RE.sub(" ", str(value or "")).strip()
    return " ".join(cleaned.split())[:max_len]


def validate_email_address(address: str) -> str:
    cleaned = sanitize_header_value(address, max_len=254).lower()
    if not re.match(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$", cleaned):
        raise ValidationError("Invalid email recipient address.")
    return cleaned


def build_complaint_email_message(
    *,
    reference_number: str,
    subject_line: str,
    intended_authority_name: str,
    intended_department: str,
    intended_authority_email: Optional[str],
    recipient_email: str,
    sender_email: str,
    category_name: str,
    category_id: str,
    formal_description: str,
    public_safety_impact: str,
    action_required: str,
    landmark: str,
    location: LocationInfo,
    image_url: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_mime_type: Optional[str] = None,
    attachment_ext: Optional[str] = None,
    citizen_name: Optional[str] = None,
    citizen_email: Optional[str] = None,
    citizen_mobile: Optional[str] = None,
    share_personal_info: bool = True,
    is_demo: bool = True,
    in_reply_to: Optional[str] = None,
) -> Tuple[EmailMessage, str]:
    """
    Build a responsive HTML + plain-text complaint email with strict HTML escaping,
    header-injection sanitization, clickable map URLs, and optional validated photo attachment.
    """
    clean_ref = sanitize_header_value(reference_number, 64)
    clean_subject = sanitize_header_value(subject_line, 180)
    to_addr = validate_email_address(recipient_email)
    from_addr = validate_email_address(sender_email)

    osm_url = location.osm_url
    gmaps_url = location.google_maps_url
    if not osm_url or not gmaps_url:
        osm_url, gmaps_url = build_map_links(location.latitude, location.longitude)

    msg = EmailMessage()
    msg["Subject"] = f"[{clean_ref}] {clean_subject}"
    clean_display = sanitize_header_value(citizen_name, 80) if (citizen_name and share_personal_info) else "CivicX Citizen"
    msg["From"] = f"{clean_display} via CivicX <{from_addr}>"
    msg["To"] = to_addr
    rfc_msg_id = make_msgid(domain=from_addr.split("@")[-1] if "@" in from_addr else "civicx.local")
    msg["Message-ID"] = rfc_msg_id
    submitted_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if in_reply_to:
        safe_reply = sanitize_header_value(in_reply_to, 200)
        msg["In-Reply-To"] = safe_reply
        msg["References"] = safe_reply
    msg["Reply-To"] = from_addr

    demo_notice_plain = (
        f"*** DEMONSTRATION ONLY ***\n"
        f"Intended Responsible Authority: {intended_authority_name}\n"
        f"Verified Intended Gov Contact: {intended_authority_email or 'Official Portal Handoff / Pending Directory'}\n"
        f"Actual Demo Recipient: {to_addr}\n"
        f"Sent From Citizen Gmail: {from_addr}\n"
        f"Submitted Timestamp: {submitted_ts}\n"
        f"IMPORTANT: No official government complaint has been registered.\n\n"
        if is_demo
        else f"Sent From Citizen Gmail: {from_addr}\nSubmitted Timestamp: {submitted_ts}\n\n"
    )

    citizen_block_plain = (
        f"Citizen Name: {citizen_name or 'Verified CivicX Citizen'}\n"
        f"Citizen Email: {citizen_email or 'Withheld'}\n"
        f"Citizen Mobile: {citizen_mobile or 'Not provided'}\n"
        if share_personal_info
        else "Citizen Details: Withheld per citizen privacy choice.\n"
    )

    acc_str = f"±{round(location.gps_accuracy)}m" if location.gps_accuracy is not None else "Unavailable"
    plain_text = (
        f"{demo_notice_plain}"
        f"CivicX Reference: {clean_ref}\n"
        f"Responsible Authority: {intended_authority_name}\n"
        f"Department / Sector: {intended_department}\n"
        f"Category: {category_name} ({category_id})\n"
        f"Address: {location.formatted_address}\n"
        f"State: {location.state or 'N/A'} | District: {location.district or 'N/A'} | Municipality/City: {location.city or 'N/A'}\n"
        f"GPS Coordinates: {location.latitude:.6f}, {location.longitude:.6f} (Accuracy: {acc_str})\n"
        f"Nearest Landmark: {landmark}\n"
        f"OpenStreetMap Link: {osm_url}\n"
        f"Google Maps Link: {gmaps_url}\n\n"
        f"Description:\n{formal_description}\n\n"
        f"Public Safety Impact:\n{public_safety_impact}\n\n"
        f"Requested Corrective Action:\n{action_required}\n\n"
        f"Evidence Photo URL: {image_url or 'Attached directly'}\n\n"
        f"{citizen_block_plain}"
    )

    esc = html.escape
    demo_banner_html = ""
    if is_demo:
        demo_banner_html = f"""
        <div style="background:#FEF3C7;border:1px solid #F59E0B;border-radius:12px;padding:14px 16px;margin-bottom:18px;color:#78350F;font-size:13px;">
          <div style="font-weight:700;text-transform:uppercase;letter-spacing:0.04em;margin-bottom:4px;">Demonstration Only — No Official Government Complaint Registered</div>
          <div><strong>Intended Government Authority:</strong> {esc(intended_authority_name)} ({esc(intended_authority_email or 'Official Portal / Directory Pending')})</div>
          <div><strong>Actual Approved Demo Recipient:</strong> {esc(to_addr)}</div>
        </div>
        """

    citizen_html = (
        f"""
        <tr><td style="padding:6px 0;color:#64748B;">Citizen Name</td><td style="padding:6px 0;font-weight:600;color:#0F172A;">{esc(citizen_name or 'Citizen')}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Email</td><td style="padding:6px 0;color:#0F172A;">{esc(citizen_email or 'N/A')}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Mobile</td><td style="padding:6px 0;color:#0F172A;">{esc(citizen_mobile or 'Not provided')}</td></tr>
        """
        if share_personal_info
        else """<tr><td colspan="2" style="padding:6px 0;color:#64748B;">Citizen contact details withheld by citizen preference.</td></tr>"""
    )

    photo_link_html = (
        f'<a href="{esc(image_url)}" style="color:#2563EB;font-weight:600;">View Evidence Photograph</a>'
        if image_url
        else "See attached photograph"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:24px;background:#F8FAFC;font-family:Arial,Helvetica,sans-serif;color:#0F172A;">
  <div style="max-width:640px;margin:0 auto;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:16px;overflow:hidden;">
    <div style="background:#0F172A;color:#FFFFFF;padding:18px 24px;">
      <div style="font-size:18px;font-weight:700;">CivicX Civic Grievance Dispatch</div>
      <div style="font-size:12px;color:#CBD5E1;margin-top:2px;">Reference: {esc(clean_ref)}</div>
    </div>
    <div style="padding:22px 24px;">
      {demo_banner_html}
      <h2 style="margin:0 0 10px 0;font-size:17px;color:#0F172A;">{esc(clean_subject)}</h2>
      <p style="margin:0 0 16px 0;font-size:14px;line-height:1.55;color:#1E293B;">{esc(formal_description)}</p>

      <table style="width:100%;border-collapse:collapse;font-size:13px;border-top:1px solid #E2E8F0;border-bottom:1px solid #E2E8F0;margin-bottom:16px;">
        <tr><td style="padding:7px 0;color:#64748B;width:36%;">Authority</td><td style="padding:7px 0;font-weight:600;">{esc(intended_authority_name)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Department / Sector</td><td style="padding:7px 0;">{esc(intended_department)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Category</td><td style="padding:7px 0;">{esc(category_name)} ({esc(category_id)})</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Address</td><td style="padding:7px 0;">{esc(location.formatted_address)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Municipality / District / State</td><td style="padding:7px 0;">{esc(location.city or 'N/A')}, {esc(location.district or 'N/A')}, {esc(location.state or 'N/A')}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Landmark</td><td style="padding:7px 0;">{esc(landmark)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">GPS &amp; Accuracy</td><td style="padding:7px 0;font-family:monospace;">{location.latitude:.6f}, {location.longitude:.6f} ({esc(acc_str)})</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Safety Impact</td><td style="padding:7px 0;">{esc(public_safety_impact)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Action Required</td><td style="padding:7px 0;">{esc(action_required)}</td></tr>
        <tr><td style="padding:7px 0;color:#64748B;">Evidence Photo</td><td style="padding:7px 0;">{photo_link_html}</td></tr>
        {citizen_html}
      </table>

      <div style="margin-top:12px;">
        <a href="{esc(osm_url)}" style="display:inline-block;background:#2563EB;color:#FFFFFF;text-decoration:none;padding:9px 14px;border-radius:8px;font-size:13px;font-weight:600;margin-right:8px;">OpenStreetMap Location</a>
        <a href="{esc(gmaps_url)}" style="display:inline-block;background:#F1F5F9;color:#0F172A;text-decoration:none;padding:9px 14px;border-radius:8px;font-size:13px;font-weight:600;border:1px solid #CBD5E1;">Google Maps Pin</a>
      </div>
    </div>
  </div>
</body>
</html>
"""

    msg.set_content(plain_text)
    msg.add_alternative(html_body, subtype="html")

    if attachment_bytes and attachment_mime_type in {"image/jpeg", "image/png", "image/webp"}:
        if len(attachment_bytes) <= 8 * 1024 * 1024:
            maintype, subtype = attachment_mime_type.split("/", 1)
            ext = (attachment_ext or subtype).lstrip(".")
            msg.add_attachment(
                attachment_bytes,
                maintype=maintype,
                subtype=subtype,
                filename=f"{clean_ref}.{ext}",
            )

    return msg, rfc_msg_id


def dispatch_citizen_gmail_complaint(
    *,
    settings: Settings,
    repo: Any,
    user_id: str,
    reference_number: str,
    subject_line: str,
    intended_authority_name: str,
    intended_department: str,
    intended_authority_email: Optional[str],
    category_name: str,
    category_id: str,
    formal_description: str,
    public_safety_impact: str,
    action_required: str,
    landmark: str,
    location: LocationInfo,
    image_url: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_mime_type: Optional[str] = None,
    attachment_ext: Optional[str] = None,
    citizen_name: Optional[str] = None,
    citizen_email: Optional[str] = None,
    citizen_mobile: Optional[str] = None,
    share_personal_info: bool = True,
    requested_recipient: Optional[str] = None,
    is_demo: Optional[bool] = None,
    gmail_service: Optional[GmailService] = None,
) -> Dict[str, Any]:
    """
    Send a confirmed civic complaint directly from the authenticated citizen's own connected Gmail
    via Gmail API (`users.messages.send`). Never uses a centralized SMTP sender or spoofs addresses.
    """
    demo_mode = settings.is_demo_mode if is_demo is None else bool(is_demo)

    if demo_mode:
        target_recipient = settings.DEMO_RECIPIENT_EMAIL.strip().lower()
        if not target_recipient:
            raise ValidationError(
                "DEMO_RECIPIENT_EMAIL is not configured on the server; cannot send demo complaint email."
            )
        validate_email_address(target_recipient)
        if requested_recipient and requested_recipient.strip().lower() != target_recipient:
            raise ValidationError(
                "In DEMO mode, complaint emails are strictly restricted to the configured DEMO_RECIPIENT_EMAIL."
            )
    else:
        raw_target = (requested_recipient or intended_authority_email or "").strip().lower()
        if not raw_target:
            raise ValidationError("No verified government recipient email is available for this authority.")
        target_recipient = validate_email_address(raw_target)

    conn = repo.get_gmail_connection(str(user_id)) if hasattr(repo, "get_gmail_connection") else None
    if not conn or str(conn.get("connection_status") or "").lower() not in {"connected", "active"}:
        raise ValidationError(
            "Connect your Gmail account first to send this complaint from your email and enable automatic tracking.",
            details={"code": "GMAIL_NOT_CONNECTED"},
        )

    granted = set(conn.get("granted_scopes") or [])
    if GMAIL_SEND_SCOPE not in granted:
        raise AuthenticationError(
            "Gmail send permission (gmail.send) has not been granted. Please reconnect Gmail."
        )

    sender_email = validate_email_address(str(conn.get("gmail_email") or ""))
    if demo_mode and sender_email == target_recipient:
        raise ValidationError(
            f"Your connected Gmail ({sender_email}) is configured as the Demo Authority inbox ({target_recipient}). "
            "Please connect a different citizen Gmail account for a realistic demonstration."
        )

    msg, rfc_msg_id = build_complaint_email_message(
        reference_number=reference_number,
        subject_line=subject_line,
        intended_authority_name=intended_authority_name,
        intended_department=intended_department,
        intended_authority_email=intended_authority_email,
        recipient_email=target_recipient,
        sender_email=sender_email,
        category_name=category_name,
        category_id=category_id,
        formal_description=formal_description,
        public_safety_impact=public_safety_impact,
        action_required=action_required,
        landmark=landmark,
        location=location,
        image_url=image_url,
        attachment_bytes=attachment_bytes,
        attachment_mime_type=attachment_mime_type,
        attachment_ext=attachment_ext,
        citizen_name=citizen_name,
        citizen_email=citizen_email or sender_email,
        citizen_mobile=citizen_mobile,
        share_personal_info=share_personal_info,
        is_demo=demo_mode,
    )

    try:
        gm = gmail_service or GmailService(settings)
        access_token = gm.refresh_user_access_token(conn, repo)
        sent = gm.send_mime_message(access_token, msg)
        return {
            "delivered": True,
            "channel": "gmail_api",
            "sender": sender_email,
            "recipient": target_recipient,
            "intended_authority_email": intended_authority_email,
            "rfc_message_id": rfc_msg_id,
            "gmail_message_id": sent.get("id"),
            "gmail_thread_id": sent.get("threadId"),
            "subject": msg["Subject"],
            "message": (
                f"{'Demonstration' if demo_mode else 'Official grievance'} email sent via Gmail API "
                f"from {sender_email} to {target_recipient}."
            ),
        }
    except (ValidationError, AuthenticationError):
        raise
    except Exception as exc:
        logger.warning("Per-user Gmail API send failed (%s).", type(exc).__name__)
        return {
            "delivered": False,
            "channel": "gmail_api_failed",
            "sender": sender_email,
            "recipient": target_recipient,
            "intended_authority_email": intended_authority_email,
            "rfc_message_id": rfc_msg_id,
            "gmail_message_id": None,
            "gmail_thread_id": None,
            "subject": msg["Subject"],
            "error": type(exc).__name__,
            "message": f"Gmail API delivery failed ({type(exc).__name__}).",
        }


def dispatch_demo_complaint_email(
    *,
    settings: Settings,
    reference_number: str,
    subject_line: str,
    intended_authority_name: str,
    intended_department: str,
    intended_authority_email: Optional[str],
    category_name: str,
    category_id: str,
    formal_description: str,
    public_safety_impact: str,
    action_required: str,
    landmark: str,
    location: LocationInfo,
    image_url: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_mime_type: Optional[str] = None,
    attachment_ext: Optional[str] = None,
    citizen_name: Optional[str] = None,
    citizen_email: Optional[str] = None,
    citizen_mobile: Optional[str] = None,
    share_personal_info: bool = True,
    requested_recipient: Optional[str] = None,
    repo: Any = None,
    user_id: Optional[str] = None,
    smtp_factory: Callable[..., Any] = smtplib.SMTP,
    gmail_service: Optional[GmailService] = None,
) -> Dict[str, Any]:
    """
    Demo complaint email dispatcher. Uses the citizen's authorized per-user Gmail connection;
    centralized SMTP is no longer used for citizen complaint submission.
    """
    demo_recipient = settings.DEMO_RECIPIENT_EMAIL.strip().lower()
    if not demo_recipient:
        return {
            "delivered": False,
            "channel": "demo_unconfigured",
            "sender": None,
            "recipient": None,
            "intended_authority_email": intended_authority_email,
            "rfc_message_id": None,
            "gmail_message_id": None,
            "gmail_thread_id": None,
            "message": "DEMO_RECIPIENT_EMAIL is not configured in .env; created verified demonstration record locally without external email send.",
        }

    validate_email_address(demo_recipient)
    if requested_recipient and requested_recipient.strip().lower() != demo_recipient:
        raise ValidationError(
            "In DEMO mode, complaint emails are strictly restricted to the configured DEMO_RECIPIENT_EMAIL."
        )

    if repo is not None and user_id:
        return dispatch_citizen_gmail_complaint(
            settings=settings,
            repo=repo,
            user_id=user_id,
            reference_number=reference_number,
            subject_line=subject_line,
            intended_authority_name=intended_authority_name,
            intended_department=intended_department,
            intended_authority_email=intended_authority_email,
            category_name=category_name,
            category_id=category_id,
            formal_description=formal_description,
            public_safety_impact=public_safety_impact,
            action_required=action_required,
            landmark=landmark,
            location=location,
            image_url=image_url,
            attachment_bytes=attachment_bytes,
            attachment_mime_type=attachment_mime_type,
            attachment_ext=attachment_ext,
            citizen_name=citizen_name,
            citizen_email=citizen_email,
            citizen_mobile=citizen_mobile,
            share_personal_info=share_personal_info,
            requested_recipient=requested_recipient,
            is_demo=True,
            gmail_service=gmail_service,
        )

    raise ValidationError(
        "Centralized SMTP complaint submission is disabled. Citizens must authorize Gmail to submit complaint emails.",
        details={"code": "GMAIL_NOT_CONNECTED"},
    )


def build_simulated_authority_reply_email(
    *,
    settings: Settings,
    reference_number: str,
    authority_name: str,
    stage: str,
    recipient_email: str,
    sender_email: str,
    official_ticket_id: Optional[str] = None,
    work_completion_percentage: Optional[int] = None,
    expected_completion_date: Optional[str] = None,
    in_reply_to: Optional[str] = None,
) -> EmailMessage:
    """Build a clearly labeled simulated authority reply for DEMO MODE testing & presentations."""
    stage_norm = stage.strip().lower()
    if stage_norm == "acknowledgement":
        subj = f"Re: [{reference_number}] Acknowledgement of Civic Grievance"
        body = (
            f"[SIMULATED DEMO REPLY — NOT AN OFFICIAL GOVERNMENT EMAIL]\n\n"
            f"Dear Citizen,\n"
            f"Your civic grievance under reference {reference_number} has been acknowledged by the "
            f"{authority_name} demo desk and registered for municipal review.\n"
            + (f"Simulated Demo Ticket ID: {official_ticket_id}\n" if official_ticket_id else "")
        )
    elif stage_norm == "work_started":
        subj = f"Re: [{reference_number}] Field Inspection Completed & Repair Work Started"
        pct_line = f"Reported Work Progress: {work_completion_percentage}%\n" if work_completion_percentage is not None else ""
        eta_line = f"Expected Completion Date: {expected_completion_date}\n" if expected_completion_date else ""
        body = (
            f"[SIMULATED DEMO REPLY — NOT AN OFFICIAL GOVERNMENT EMAIL]\n\n"
            f"Inspection for complaint {reference_number} has been completed by the municipal engineering crew, "
            f"and repair work has started on site.\n"
            f"{pct_line}{eta_line}"
        )
    else:
        subj = f"Re: [{reference_number}] Authority Reported Resolution"
        body = (
            f"[SIMULATED DEMO REPLY — NOT AN OFFICIAL GOVERNMENT EMAIL]\n\n"
            f"The municipal field team reports that the civic issue under reference {reference_number} "
            f"has been resolved. Please verify at the site whether the problem has actually been fixed.\n"
        )

    msg = EmailMessage()
    msg["Subject"] = sanitize_header_value(subj, 180)
    msg["From"] = validate_email_address(sender_email)
    msg["To"] = validate_email_address(recipient_email)
    msg["Message-ID"] = make_msgid(domain="demo.civicx.local")
    msg["X-CivicX-Simulated"] = "true"
    if in_reply_to:
        safe_reply = sanitize_header_value(in_reply_to, 200)
        msg["In-Reply-To"] = safe_reply
        msg["References"] = safe_reply
    msg.set_content(body)
    return msg
