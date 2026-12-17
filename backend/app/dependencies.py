from pathlib import Path
from typing import Dict

from fastapi import Depends, Request

from app.authority.authority_resolver import AuthorityResolver
from app.authority.registry import AuthorityRegistry
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import get_token_payload
from app.database.mongodb import MongoRepository


def get_repository(request: Request) -> MongoRepository:
    return request.app.state.repo


def get_authority_registry(request: Request) -> AuthorityRegistry:
    return request.app.state.registry


def get_authority_resolver(request: Request) -> AuthorityResolver:
    return request.app.state.resolver


def get_rag_retriever(request: Request):
    return getattr(request.app.state, "rag_retriever", None)


def get_staging_dir(request: Request) -> Path:
    staging_dir: Path = request.app.state.staging_dir
    staging_dir.mkdir(parents=True, exist_ok=True)
    return staging_dir


def get_current_user(
    token_payload: Dict = Depends(get_token_payload),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
) -> Dict:
    """Resolve authenticated citizen profile from MongoDB without exposing password_hash."""
    jti = token_payload.get("jti")
    if jti and hasattr(repo, "is_token_revoked") and repo.is_token_revoked(str(jti)):
        raise AuthenticationError("Session has been logged out. Please sign in again.")
    user_id = str(token_payload["sub"])
    user = repo.get_user_by_id(user_id)
    if not user:
        raise AuthenticationError("User account no longer exists.")
    if user.get("is_active") is False:
        raise AuthenticationError("This account has been deactivated.")
    sanitized = dict(user)
    sanitized.pop("password_hash", None)
    return sanitized
