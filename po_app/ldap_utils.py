from __future__ import annotations

from dataclasses import dataclass

from flask import current_app
from ldap3 import ALL, Connection, Server

from . import db
from .models import LdapConfig, User


@dataclass
class LdapResult:
    success: bool
    email: str | None = None
    error: str | None = None


def get_active_ldap_config() -> LdapConfig | None:
    return db.session.execute(
        db.select(LdapConfig).order_by(LdapConfig.id.desc())
    ).scalar_one_or_none()


def authenticate_via_ldap(username: str, password: str) -> LdapResult:
    config = get_active_ldap_config()
    if not config:
        return LdapResult(success=False, error="LDAP is not configured")

    if not password:
        return LdapResult(success=False, error="Password required")

    server = Server(
        config.server_uri,
        get_info=ALL,
        connect_timeout=current_app.config.get("LDAP_TIMEOUT", 5),
    )

    try:
        if config.bind_dn:
            bind_conn = Connection(
                server,
                user=config.bind_dn,
                password=config.bind_password or "",
                receive_timeout=current_app.config.get("LDAP_TIMEOUT", 5),
                raise_exceptions=True,
            )
            bind_conn.open()
            bind_conn.bind()
        else:
            bind_conn = Connection(
                server,
                receive_timeout=current_app.config.get("LDAP_TIMEOUT", 5),
                raise_exceptions=True,
            )
            bind_conn.open()
            bind_conn.bind()
    except Exception as exc:  # pragma: no cover - network errors
        return LdapResult(success=False, error=f"Unable to connect to LDAP server: {exc}")

    search_base = config.user_search_base or ""
    search_filter = config.user_search_filter.format(username=username)
    try:
        bind_conn.search(
            search_base,
            search_filter,
            attributes=[config.email_attribute, "mail", "cn"],
        )
    except Exception as exc:  # pragma: no cover
        return LdapResult(success=False, error=f"LDAP search failed: {exc}")

    if not bind_conn.entries:
        return LdapResult(success=False, error="User not found in LDAP")

    entry = bind_conn.entries[0]
    user_dn = entry.entry_dn
    email = None
    if hasattr(entry, config.email_attribute):
        email = getattr(entry, config.email_attribute).value
    elif hasattr(entry, "mail"):
        email = entry.mail.value

    user_conn = Connection(
        server,
        user=user_dn,
        password=password,
        receive_timeout=current_app.config.get("LDAP_TIMEOUT", 5),
    )
    if not user_conn.bind():
        return LdapResult(success=False, error="Invalid LDAP credentials")

    return LdapResult(success=True, email=email)


def sync_ldap_user(username: str, email: str | None, is_admin: bool = False) -> User:
    user = db.session.execute(
        db.select(User).where(User.username == username)
    ).scalar_one_or_none()
    if not user:
        user = User(username=username, auth_source="ldap", is_admin=is_admin)
        db.session.add(user)
    user.email = email or user.email
    user.auth_source = "ldap"
    db.session.add(user)
    db.session.commit()
    return user
