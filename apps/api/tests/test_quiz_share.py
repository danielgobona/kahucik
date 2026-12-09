import uuid
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from kahucik_api.models.entities import Quiz, QuizShare, User
from kahucik_api.schemas.quiz import QuizShareCreate
from kahucik_api.services.quiz_service import can_access_quiz, resolve_share_recipient


def _user(user_id: uuid.UUID | None = None) -> User:
    return User(
        id=user_id or uuid.uuid4(),
        nickname="alice",
        nickname_normalized="alice",
        email="alice@example.com",
        email_normalized="alice@example.com",
        password_hash="x",
    )


def test_share_create_normalizes_email():
    body = QuizShareCreate(email="  Bob@Example.COM  ")
    assert body.email == "bob@example.com"


def test_share_create_rejects_invalid_email():
    with pytest.raises(ValidationError):
        QuizShareCreate(email="not-an-email")


def test_missing_user_raises_not_found():
    with pytest.raises(HTTPException) as exc:
        resolve_share_recipient(
            None,
            actor_id=uuid.uuid4(),
            owner_id=uuid.uuid4(),
            already_shared=False,
        )
    assert exc.value.status_code == 404
    assert exc.value.detail == "User not found"


def test_cannot_share_with_yourself():
    actor = _user()
    with pytest.raises(HTTPException) as exc:
        resolve_share_recipient(
            actor,
            actor_id=actor.id,
            owner_id=actor.id,
            already_shared=False,
        )
    assert exc.value.status_code == 400
    assert exc.value.detail == "Cannot share a quiz with yourself"


def test_already_has_access_if_owner():
    owner = _user()
    actor = _user()
    with pytest.raises(HTTPException) as exc:
        resolve_share_recipient(
            owner,
            actor_id=actor.id,
            owner_id=owner.id,
            already_shared=False,
        )
    assert exc.value.status_code == 409
    assert exc.value.detail == "User already has access"


def test_already_shared_user_conflict():
    actor = _user()
    recipient = _user()
    with pytest.raises(HTTPException) as exc:
        resolve_share_recipient(
            recipient,
            actor_id=actor.id,
            owner_id=actor.id,
            already_shared=True,
        )
    assert exc.value.status_code == 409
    assert exc.value.detail == "User already has access"


def test_valid_recipient_is_returned():
    actor = _user()
    recipient = _user()
    result = resolve_share_recipient(
        recipient,
        actor_id=actor.id,
        owner_id=actor.id,
        already_shared=False,
    )
    assert result is recipient


def test_owner_and_shared_user_can_access_quiz():
    owner = _user()
    collaborator = _user()
    outsider = _user()
    quiz = Quiz(
        id=uuid.uuid4(),
        owner_id=owner.id,
        title="Shared quiz",
        description="",
    )
    quiz.shares = [
        QuizShare(
            id=uuid.uuid4(),
            quiz_id=quiz.id,
            user_id=collaborator.id,
            created_at=datetime.now(UTC),
        )
    ]
    assert can_access_quiz(quiz, owner.id) is True
    assert can_access_quiz(quiz, collaborator.id) is True
    assert can_access_quiz(quiz, outsider.id) is False
