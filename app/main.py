import json
import uvicorn
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pathlib import Path

from app.database import Base, engine, get_db
from app.models import Topic, Quiz, Question, PlaySession
from app.schemas import (
    GenerateQuizzesRequest,
    QuestionUpdateRequest,
    QuizStatusRequest,
    SubmitPlayRequest,
)
from app.services import (
    ensure_adaptation,
    fetch_real_topics_from_web,
    generate_five_quizzes_for_topic,
    update_question_by_editor,
    evaluate_quiz_submission,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Фабрика опросников")
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))



@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/api/state")
def get_state(db: Session = Depends(get_db)):
    adapt = ensure_adaptation(db)
    topics = db.query(Topic).order_by(Topic.popularity_score.desc(), Topic.id.asc()).all()
    recent_plays = db.query(PlaySession).order_by(PlaySession.id.desc()).limit(6).all()

    topics_out = []
    for t in topics:
        quizzes_out = []
        for qz in sorted(t.quizzes, key=lambda x: x.id):
            questions_out = []
            for q in sorted(qz.questions, key=lambda x: x.id):
                questions_out.append({
                    "id": q.id,
                    "prompt": q.prompt,
                    "options": json.loads(q.options_json),
                    "correct_index": q.correct_index,
                    "difficulty": q.difficulty,
                    "media_url": q.media_url,
                    "media_source_url": q.media_source_url,
                    "fact_source_title": q.fact_source_title,
                    "fact_source_url": q.fact_source_url,
                    "fact_excerpt": q.fact_excerpt,
                    "verified_by_editor": q.verified_by_editor,
                })
            quizzes_out.append({
                "id": qz.id,
                "title": qz.title,
                "mechanic": qz.mechanic,
                "mechanic_label": qz.mechanic_label,
                "generation_rule": qz.generation_rule,
                "readiness_status": qz.readiness_status,
                "questions": questions_out,
            })

        topics_out.append({
            "id": t.id,
            "title": t.title,
            "source_name": t.source_name,
            "source_url": t.source_url,
            "popularity_score": t.popularity_score,
            "popularity_reason": t.popularity_reason,
            "summary_text": t.summary_text,
            "facts": json.loads(t.facts_json or "[]"),
            "media": json.loads(t.media_json or "[]"),
            "stage_status": t.stage_status,
            "last_error": t.last_error,
            "quizzes": quizzes_out,
        })

    return {
        "topics": topics_out,
        "adaptation": {
            "preferred_difficulty": adapt.preferred_difficulty,
            "preferred_mechanic": adapt.preferred_mechanic,
            "total_plays": adapt.total_plays,
            "total_correct": adapt.total_correct,
            "total_answered": adapt.total_answered,
            "editor_edits_count": adapt.editor_edits_count,
            "last_reason": adapt.last_reason,
        },
        "recent_plays": [
            {
                "id": p.id,
                "quiz_id": p.quiz_id,
                "score": p.score,
                "max_score": p.max_score,
            }
            for p in recent_plays
        ],
    }


@app.post("/api/topics/discover")
def discover_topics(db: Session = Depends(get_db)):
    res = fetch_real_topics_from_web(db)
    return {"ok": True, **res}


@app.post("/api/quizzes/generate")
def api_generate_quizzes(payload: GenerateQuizzesRequest, db: Session = Depends(get_db)):
    try:
        quizzes = generate_five_quizzes_for_topic(db, payload.topic_id, payload.simulate_failure)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"ok": True, "count": len(quizzes), "message": f"Создано опросников по теме: {len(quizzes)}."}


@app.put("/api/questions/{question_id}")
def api_update_question(question_id: int, payload: QuestionUpdateRequest, db: Session = Depends(get_db)):
    try:
        q = update_question_by_editor(
            db,
            question_id=question_id,
            prompt=payload.prompt,
            options=payload.options,
            correct_index=payload.correct_index,
            difficulty=payload.difficulty,
            media_url=payload.media_url,
            verified_by_editor=payload.verified_by_editor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "id": q.id, "message": f"Вопрос #{q.id} сохранён и помечен как проверенный."}


@app.post("/api/quizzes/{quiz_id}/status")
def api_set_quiz_status(quiz_id: int, payload: QuizStatusRequest, db: Session = Depends(get_db)):
    if payload.readiness_status not in ("draft", "edited", "ready"):
        raise HTTPException(status_code=400, detail="Допустимые статусы: draft, edited, ready.")
    qz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not qz:
        raise HTTPException(status_code=404, detail="Опросник не найден.")
    qz.readiness_status = payload.readiness_status
    db.commit()
    return {"ok": True, "status": qz.readiness_status}


@app.post("/api/play/submit")
def api_submit_play(payload: SubmitPlayRequest, db: Session = Depends(get_db)):
    try:
        result = evaluate_quiz_submission(db, payload.quiz_id, payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **result}
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
