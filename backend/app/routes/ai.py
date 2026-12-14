import json
import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.access import get_project, require_ai
from app.activity import log_activity
from app.ai.providers import ChatResult, ProviderError, StreamChunk
from app.ai.service import (
    analyse_project,
    assert_budget,
    build_context,
    messages_for,
    open_provider,
    record_usage,
    sources_footer,
    usage_summary,
    _history,
)
from app.database import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models import AIConversation, AIMessage, AIRecommendation, User
from app.schemas import AnalyseIn, ConversationIn, MessageIn, RecommendationPatch
from app.security import utcnow

log = logging.getLogger("app.ai.route")
router = APIRouter(prefix="/ai", tags=["ai"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _conversation(db: Session, user: User, conversation_id: uuid.UUID) -> AIConversation:
    row = (
        db.query(AIConversation)
        .filter(AIConversation.id == conversation_id, AIConversation.user_id == user.id, AIConversation.deleted_at.is_(None))
        .one_or_none()
    )
    if row is None:
        raise AppError(404, "not_found", "Conversation not found.")
    return row


@router.get("/providers/status")
def status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    return usage_summary(db, user)


@router.get("/usage")
def usage(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    return usage_summary(db, user)


@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    rows = (
        db.query(AIConversation)
        .filter(AIConversation.user_id == user.id, AIConversation.deleted_at.is_(None))
        .order_by(AIConversation.updated_at.desc())
        .limit(50)
        .all()
    )
    return {"items": [{"id": row.id, "title": row.title, "scope_type": row.scope_type, "scope_id": row.scope_id, "updated_at": row.updated_at} for row in rows]}


@router.post("/conversations", status_code=201)
def create_conversation(payload: ConversationIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    if payload.scope_type == "project" and payload.scope_id:
        get_project(db, user, payload.scope_id)
    row = AIConversation(
        organisation_id=user.organisation_id,
        user_id=user.id,
        title=payload.title.strip() or "New conversation",
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "title": row.title, "scope_type": row.scope_type, "scope_id": row.scope_id}


@router.get("/conversations/{conversation_id}")
def read_conversation(conversation_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    row = _conversation(db, user, conversation_id)
    messages = db.query(AIMessage).filter(AIMessage.conversation_id == row.id).order_by(AIMessage.created_at.asc()).all()
    return {
        "id": row.id,
        "title": row.title,
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "context_refs": message.context_refs or [],
                "created_at": message.created_at,
            }
            for message in messages
        ],
    }


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    row = _conversation(db, user, conversation_id)
    row.deleted_at = utcnow()
    db.commit()
    from fastapi import Response

    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/messages")
def post_message(conversation_id: uuid.UUID, payload: MessageIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    conversation = _conversation(db, user, conversation_id)
    assert_budget(db, user)
    history = _history(db, conversation.id)
    context, refs = build_context(db, user, scope_type=conversation.scope_type, scope_id=conversation.scope_id)
    db.add(
        AIMessage(
            conversation_id=conversation.id,
            role="user",
            content=payload.content.strip(),
            context_refs=[],
            created_at=utcnow(),
        )
    )
    if conversation.title == "New conversation":
        conversation.title = payload.content.strip()[:80]
    conversation.updated_at = utcnow()
    db.commit()
    provider = open_provider()
    prompt = messages_for(payload.content.strip(), context, history)
    footer = sources_footer(refs)
    conversation_id_value = conversation.id
    user_id = user.id
    organisation_id = user.organisation_id
    provider_name = getattr(provider, "name", "ai")

    def generate():
        from app.database import SessionLocal

        parts: list[str] = []
        usage = StreamChunk()
        stream_db = SessionLocal()
        try:
            for chunk in provider.stream(prompt):
                if chunk.delta:
                    parts.append(chunk.delta)
                    yield _sse("delta", {"content": chunk.delta})
                if chunk.tokens_in or chunk.tokens_out or chunk.cost_usd is not None:
                    usage = chunk
            if footer:
                parts.append(footer)
                yield _sse("delta", {"content": footer})
            content = "".join(parts).strip()
            result = ChatResult(
                content=content,
                model=usage.model or "",
                tokens_in=usage.tokens_in,
                tokens_out=usage.tokens_out or max(1, len(content) // 4),
                cost_usd=usage.cost_usd,
            )
            stream_user = stream_db.get(User, user_id)
            record_usage(stream_db, stream_user, provider=provider_name, model=result.model, feature="assistant", result=result)
            message = AIMessage(
                conversation_id=conversation_id_value,
                role="assistant",
                content=content,
                context_refs=refs,
                provider=provider_name,
                model=result.model,
                tokens_in=result.tokens_in,
                tokens_out=result.tokens_out,
                cost_usd=result.cost_usd or 0,
                created_at=utcnow(),
            )
            stream_db.add(message)
            stream_db.commit()
            stream_db.refresh(message)
            yield _sse("done", {"message_id": str(message.id), "conversation_id": str(conversation_id_value), "context_refs": refs})
        except ProviderError as exc:
            stream_db.rollback()
            yield _sse("error", {"message": str(exc)})
        except Exception:
            log.exception("assistant stream failed")
            stream_db.rollback()
            yield _sse("error", {"message": "The assistant failed before it could finish."})
        finally:
            stream_db.close()

    return StreamingResponse(generate(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/features/analyse-project", status_code=201)
def analyse(payload: AnalyseIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    project = get_project(db, user, payload.entity_id)
    row = analyse_project(db, user, project)
    log_activity(
        db,
        user=user,
        organisation_id=user.organisation_id,
        action="created",
        entity_type="ai_recommendation",
        entity_id=row.id,
        project_id=project.id,
        source="ai",
        changes={"feature": "analyse_project"},
    )
    db.commit()
    db.refresh(row)
    return _recommendation(row)


@router.get("/recommendations")
def list_recommendations(
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_ai(user)
    query = db.query(AIRecommendation).filter(AIRecommendation.organisation_id == user.organisation_id, AIRecommendation.deleted_at.is_(None))
    if user.role != "admin":
        query = query.filter(AIRecommendation.user_id == user.id)
    if entity_type:
        query = query.filter(AIRecommendation.entity_type == entity_type)
    if entity_id:
        if entity_type == "project" or entity_type is None:
            get_project(db, user, entity_id)
        query = query.filter(AIRecommendation.entity_id == entity_id)
    rows = query.order_by(AIRecommendation.created_at.desc()).limit(20).all()
    return {"items": [_recommendation(row) for row in rows]}


@router.patch("/recommendations/{recommendation_id}")
def edit_recommendation(recommendation_id: uuid.UUID, payload: RecommendationPatch, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    row = db.get(AIRecommendation, recommendation_id)
    if row is None or row.deleted_at is not None or row.organisation_id != user.organisation_id:
        raise AppError(404, "not_found", "Recommendation not found.")
    if user.role != "admin" and row.user_id != user.id:
        raise AppError(404, "not_found", "Recommendation not found.")
    row.output_text = payload.output_text
    row.updated_at = utcnow()
    db.commit()
    return _recommendation(row)


@router.delete("/recommendations/{recommendation_id}", status_code=204)
def delete_recommendation(recommendation_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    row = db.get(AIRecommendation, recommendation_id)
    if row is None or row.deleted_at is not None or row.organisation_id != user.organisation_id:
        raise AppError(404, "not_found", "Recommendation not found.")
    if user.role != "admin" and row.user_id != user.id:
        raise AppError(404, "not_found", "Recommendation not found.")
    row.deleted_at = utcnow()
    db.commit()
    from fastapi import Response

    return Response(status_code=204)


def _recommendation(row: AIRecommendation) -> dict:
    return {
        "id": row.id,
        "feature": row.feature,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "output": row.output,
        "output_text": row.output_text,
        "provider": row.provider,
        "model": row.model,
        "cost_usd": float(row.cost_usd or 0),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }
