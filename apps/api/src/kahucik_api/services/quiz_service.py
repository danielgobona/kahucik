from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from kahucik_api.models.entities import (
    Question,
    QuestionOption,
    QuestionType,
    Quiz,
    QuizShare,
    QuizStatus,
    User,
)
from kahucik_api.schemas.quiz import QuestionIn, QuizCreate, QuizOut, QuizShareOut, QuizSummary, QuizUpdate
from kahucik_api.services.normalize import normalize_email


async def create_quiz(db: AsyncSession, owner_id: uuid.UUID, data: QuizCreate) -> Quiz:
    quiz = Quiz(owner_id=owner_id, title=data.title, description=data.description)
    db.add(quiz)
    await db.flush()
    return quiz


def can_access_quiz(quiz: Quiz, user_id: uuid.UUID) -> bool:
    if quiz.owner_id == user_id:
        return True
    return any(share.user_id == user_id for share in quiz.shares)


def _quiz_load_options():
    return (
        selectinload(Quiz.questions).selectinload(Question.options),
        selectinload(Quiz.owner),
        selectinload(Quiz.shares).selectinload(QuizShare.user),
    )


async def load_quiz(db: AsyncSession, quiz_id: uuid.UUID) -> Quiz:
    result = await db.execute(
        select(Quiz).options(*_quiz_load_options()).where(Quiz.id == quiz_id)
    )
    quiz = result.scalar_one_or_none()
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")
    return quiz


async def get_accessible_quiz(db: AsyncSession, quiz_id: uuid.UUID, user_id: uuid.UUID) -> Quiz:
    quiz = await load_quiz(db, quiz_id)
    if not can_access_quiz(quiz, user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")
    return quiz


def serialize_quiz(quiz: Quiz, user_id: uuid.UUID) -> QuizOut:
    return QuizOut.model_validate(quiz).model_copy(
        update={
            "owner_nickname": quiz.owner.nickname,
            "is_owner": quiz.owner_id == user_id,
        }
    )


def serialize_quiz_summary(quiz: Quiz, user_id: uuid.UUID) -> QuizSummary:
    return QuizSummary(
        id=quiz.id,
        title=quiz.title,
        description=quiz.description,
        status=quiz.status.value,
        question_count=len(quiz.questions),
        updated_at=quiz.updated_at,
        is_owner=quiz.owner_id == user_id,
        owner_nickname=quiz.owner.nickname,
    )


def serialize_share(share: QuizShare) -> QuizShareOut:
    return QuizShareOut(
        id=share.id,
        user_id=share.user_id,
        nickname=share.user.nickname,
        email=share.user.email,
        created_at=share.created_at,
    )


def resolve_share_recipient(
    recipient: User | None,
    *,
    actor_id: uuid.UUID,
    owner_id: uuid.UUID,
    already_shared: bool,
) -> User:
    if recipient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if recipient.id == actor_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot share a quiz with yourself",
        )
    if recipient.id == owner_id or already_shared:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already has access",
        )
    return recipient


async def list_quizzes(
    db: AsyncSession,
    owner_id: uuid.UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Quiz], int]:
    filters = (Quiz.owner_id == owner_id, Quiz.status != QuizStatus.ARCHIVED)
    total = int(
        (
            await db.execute(select(func.count()).select_from(Quiz).where(*filters))
        ).scalar_one()
    )
    result = await db.execute(
        select(Quiz)
        .options(selectinload(Quiz.questions), selectinload(Quiz.owner))
        .where(*filters)
        .order_by(Quiz.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all()), total


async def list_shared_quizzes(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Quiz], int]:
    filters = (QuizShare.user_id == user_id, Quiz.status != QuizStatus.ARCHIVED)
    total = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Quiz)
                .join(QuizShare, QuizShare.quiz_id == Quiz.id)
                .where(*filters)
            )
        ).scalar_one()
    )
    result = await db.execute(
        select(Quiz)
        .join(QuizShare, QuizShare.quiz_id == Quiz.id)
        .options(selectinload(Quiz.questions), selectinload(Quiz.owner))
        .where(*filters)
        .order_by(Quiz.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().unique().all()), total


async def find_user_by_email(db: AsyncSession, email: str) -> User | None:
    email_n = normalize_email(email)
    if not email_n:
        return None
    result = await db.execute(select(User).where(User.email_normalized == email_n))
    return result.scalar_one_or_none()


async def share_quiz(db: AsyncSession, quiz: Quiz, actor_id: uuid.UUID, email: str) -> QuizShare:
    recipient = await find_user_by_email(db, email)
    already_shared = False
    if recipient is not None:
        existing = await db.scalar(
            select(QuizShare.id).where(
                QuizShare.quiz_id == quiz.id,
                QuizShare.user_id == recipient.id,
            )
        )
        already_shared = existing is not None
    recipient = resolve_share_recipient(
        recipient,
        actor_id=actor_id,
        owner_id=quiz.owner_id,
        already_shared=already_shared,
    )
    share = QuizShare(quiz_id=quiz.id, user_id=recipient.id)
    db.add(share)
    await db.flush()
    share.user = recipient
    return share


async def unshare_quiz(db: AsyncSession, quiz: Quiz, share_id: uuid.UUID) -> None:
    share = await db.scalar(
        select(QuizShare).where(QuizShare.id == share_id, QuizShare.quiz_id == quiz.id)
    )
    if share is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share not found")
    await db.execute(delete(QuizShare).where(QuizShare.id == share.id))
    await db.flush()


def _replace_questions(quiz: Quiz, questions: list[QuestionIn]) -> None:
    quiz.questions.clear()
    for idx, q in enumerate(questions):
        question = Question(
            id=q.id or uuid.uuid4(),
            position=idx,
            type=QuestionType(q.type),
            text=q.text,
            timer_seconds=q.timer_seconds,
            image_id=q.image_id,
        )
        for oidx, opt in enumerate(q.options):
            question.options.append(
                QuestionOption(
                    id=opt.id or uuid.uuid4(),
                    position=oidx,
                    text=opt.text,
                    is_correct=opt.is_correct if q.type != "puzzle" else False,
                    correct_order=opt.correct_order if q.type == "puzzle" else None,
                    image_id=opt.image_id,
                )
            )
        quiz.questions.append(question)


async def update_quiz(db: AsyncSession, quiz: Quiz, data: QuizUpdate) -> Quiz:
    if quiz.status == QuizStatus.ARCHIVED:
        raise HTTPException(status_code=400, detail="Archived quiz cannot be edited")
    if data.title is not None:
        quiz.title = data.title
    if data.description is not None:
        quiz.description = data.description
    if data.questions is not None:
        if quiz.status == QuizStatus.PUBLISHED:
            quiz.status = QuizStatus.DRAFT
            quiz.published_at = None
        _replace_questions(quiz, data.questions)
    quiz.updated_at = datetime.now(UTC)
    await db.flush()
    return await load_quiz(db, quiz.id)


async def publish_quiz(db: AsyncSession, quiz: Quiz) -> Quiz:
    if not quiz.questions:
        raise HTTPException(status_code=400, detail="Quiz needs at least one question")
    quiz.status = QuizStatus.PUBLISHED
    quiz.published_at = datetime.now(UTC)
    quiz.updated_at = datetime.now(UTC)
    await db.flush()
    return quiz


async def unpublish_quiz(db: AsyncSession, quiz: Quiz) -> Quiz:
    quiz.status = QuizStatus.DRAFT
    quiz.published_at = None
    quiz.updated_at = datetime.now(UTC)
    await db.flush()
    return quiz


async def archive_quiz(db: AsyncSession, quiz: Quiz) -> Quiz:
    quiz.status = QuizStatus.ARCHIVED
    quiz.updated_at = datetime.now(UTC)
    await db.flush()
    return quiz


async def duplicate_quiz(db: AsyncSession, quiz: Quiz, owner_id: uuid.UUID) -> Quiz:
    clone = Quiz(
        owner_id=owner_id,
        title=f"{quiz.title} (copy)",
        description=quiz.description,
        status=QuizStatus.DRAFT,
    )
    for q in quiz.questions:
        nq = Question(
            position=q.position,
            type=q.type,
            text=q.text,
            timer_seconds=q.timer_seconds,
            image_id=q.image_id,
        )
        for o in q.options:
            nq.options.append(
                QuestionOption(
                    position=o.position,
                    text=o.text,
                    is_correct=o.is_correct,
                    correct_order=o.correct_order,
                    image_id=o.image_id,
                )
            )
        clone.questions.append(nq)
    db.add(clone)
    await db.flush()
    return await load_quiz(db, clone.id)


def quiz_snapshot(quiz: Quiz) -> dict:
    questions = []
    for q in sorted(quiz.questions, key=lambda x: x.position):
        options = []
        for o in sorted(q.options, key=lambda x: x.position):
            options.append(
                {
                    "id": str(o.id),
                    "text": o.text,
                    "is_correct": o.is_correct,
                    "correct_order": o.correct_order,
                    "image_id": str(o.image_id) if o.image_id else None,
                    "position": o.position,
                }
            )
        questions.append(
            {
                "id": str(q.id),
                "type": q.type.value,
                "text": q.text,
                "timer_seconds": q.timer_seconds,
                "image_id": str(q.image_id) if q.image_id else None,
                "position": q.position,
                "options": options,
            }
        )
    return {
        "id": str(quiz.id),
        "title": quiz.title,
        "description": quiz.description,
        "questions": questions,
    }


def public_question(snapshot_q: dict, include_answers: bool = False) -> dict:
    options = []
    for o in snapshot_q["options"]:
        item = {
            "id": o["id"],
            "text": o["text"],
            "image_id": o["image_id"],
            "position": o["position"],
        }
        if include_answers:
            item["is_correct"] = o["is_correct"]
            item["correct_order"] = o["correct_order"]
        options.append(item)
    # Shuffle display order for players is handled client-side for puzzle; keep stable server order
    return {
        "id": snapshot_q["id"],
        "type": snapshot_q["type"],
        "text": snapshot_q["text"],
        "timer_seconds": snapshot_q["timer_seconds"],
        "image_id": snapshot_q["image_id"],
        "position": snapshot_q["position"],
        "options": options,
    }


def correct_map(snapshot_q: dict) -> dict:
    qtype = snapshot_q["type"]
    if qtype in {"quiz", "true_false"}:
        correct = next(o for o in snapshot_q["options"] if o["is_correct"])
        return {"correct_option_id": correct["id"]}
    if qtype == "multi_select":
        return {
            "correct_option_ids": [o["id"] for o in snapshot_q["options"] if o["is_correct"]],
        }
    ordered = sorted(
        snapshot_q["options"],
        key=lambda o: (o["correct_order"] is None, o["correct_order"] if o["correct_order"] is not None else 0),
    )
    return {"ordered_option_ids": [o["id"] for o in ordered]}
