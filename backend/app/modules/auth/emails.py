from app.core.config import Settings
from app.emails import render
from app.integrations.ports import EmailMessage


def _link(settings: Settings, path: str, token: str) -> str:
    # Token in the fragment: browsers never send it to a server or leak it in the Referer header.
    return f"{settings.frontend_url.rstrip('/')}/{path}#token={token}"


def verification_email(to: str, token: str, settings: Settings) -> EmailMessage:
    return render(
        "verify_email",
        to=to,
        subject="Confirm your email",
        settings=settings,
        link=_link(settings, "verify-email", token),
        hours=settings.email_verification_ttl_hours,
    )


def password_reset_email(to: str, token: str, settings: Settings) -> EmailMessage:
    return render(
        "reset_password",
        to=to,
        subject="Reset your password",
        settings=settings,
        link=_link(settings, "reset-password", token),
        minutes=settings.password_reset_ttl_minutes,
    )


def login_code_email(to: str, code: str, settings: Settings) -> EmailMessage:
    return render(
        "login_code",
        to=to,
        subject=f"{code} is your login code",
        settings=settings,
        code=code,
        minutes=settings.otp_ttl_minutes,
    )
