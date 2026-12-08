import json
from fastapi.testclient import TestClient
from app.database import Base, engine, SessionLocal
from app.models import Topic
from app.main import app

client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    t = Topic(
        slug="test-space",
        title="Тестовая миссия на Марс",
        source_name="NASA Test Source",
        source_url="https://example.com",
        popularity_score=91,
        popularity_reason="Высокий интерес в разделе науки.",
        summary_text="Исследование поверхности Марса автоматическими роверами.",
        facts_json=json.dumps([
            {"text": "Марсоход работает в кратере Езеро.", "source_title": "NASA Report", "source_url": "https://example.com"},
            {"text": "Атмосфера Марса состоит преимущественно из углекислого газа.", "source_title": "NASA Report", "source_url": "https://example.com"},
            {"text": "Средние сутки на Марсе называются солом.", "source_title": "NASA Report", "source_url": "https://example.com"},
        ], ensure_ascii=False),
        media_json=json.dumps([
            {"url": "https://example.com", "caption": "Фото кратера", "source_url": "https://example.com"}
        ], ensure_ascii=False),
    )
    db.add(t)
    db.commit()
    db.close()


def test_generate_five_quizzes_failure_retry_and_sources():
    st = client.get("/api/state").json()
    tid = st["topics"][0]["id"]

    fail = client.post("/api/quizzes/generate", json={"topic_id": tid, "simulate_failure": True})
    assert fail.status_code == 502
    st_fail = client.get("/api/state").json()
    assert st_fail["topics"][0]["stage_status"] == "failed"

    ok = client.post("/api/quizzes/generate", json={"topic_id": tid, "simulate_failure": False})
    assert ok.status_code == 200
    assert ok.json()["count"] == 5

    st_ok = client.get("/api/state").json()
    quizzes = st_ok["topics"][0]["quizzes"]
    assert len(quizzes) == 5
    mechanics = {q["mechanic"] for q in quizzes}
    assert "image_guess" in mechanics
    assert quizzes[0]["questions"][0]["fact_source_url"] == "https://example.com"


def test_editor_fix_protection_and_play_adaptation():
    tid = client.get("/api/state").json()["topics"][0]["id"]
    client.post("/api/quizzes/generate", json={"topic_id": tid})
    st = client.get("/api/state").json()
    qz = st["topics"][0]["quizzes"][0]
    q0 = qz["questions"][0]

    upd = client.put(f"/api/questions/{q0['id']}", json={
        "prompt": "Исправленный редактором вопрос: где работает марсоход?",
        "options": ["В кратере Езеро", "На Венере"],
        "correct_index": 0,
        "difficulty": "hard",
        "verified_by_editor": True,
    })
    assert upd.status_code == 200

    r_stat = client.post(f"/api/quizzes/{qz['id']}/status", json={"readiness_status": "ready"})
    assert r_stat.status_code == 200

    play = client.post("/api/play/submit", json={"quiz_id": qz["id"], "answers": [0, 0, 0]}).json()
    assert play["score"] == play["max_score"]
    assert play["details"][0]["prompt"].startswith("Исправленный редактором вопрос")
    assert play["adaptation"]["preferred_difficulty"] == "hard"
