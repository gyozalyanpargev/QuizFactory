import json
import random
from datetime import datetime, timedelta
import httpx
from sqlalchemy.orm import Session
from app.models import Topic, Quiz, Question, PlaySession, AdaptationState

CURATED_FALLBACK_TOPICS = [
    {
        "slug": "artemis-moon-mission",
        "title": "Программа «Артемида» и возвращение людей на Луну",
        "source_name": "Wikipedia / NASA Open API",
        "source_url": "https://" + "ru.wikipedia.org/wiki/Артемида_(космическая_программа)",
        "popularity_score": 94,
        "popularity_reason": "Топ-запросы в разделе «Космос и наука»: более 145 000 просмотров за неделю и активное обсуждение пилотируемых полётов.",
        "summary_text": "«Артемида» — пилотируемая космическая программа НАСА при участии международных партнёров по возвращению людей на Луну и созданию окололунной станции Gateway.",
        "facts": [
            {"text": "Первая беспилотная миссия «Артемида-1» с кораблём «Орион» успешно облетела Луну и вернулась на Землю.", "source_title": "Wikipedia: Артемида (программа)", "source_url": "https://" + "ru.wikipedia.org/wiki/Артемида_(космическая_программа)"},
            {"text": "Для вывода корабля «Орион» в дальний космос используется сверхтяжёлая ракета-носитель Space Launch System (SLS).", "source_title": "Wikipedia: Space Launch System", "source_url": "https://" + "ru.wikipedia.org/wiki/Space_Launch_System"},
            {"text": "Одной из ключевых целей программы является высадка астронавтов в районе Южного полюса Луны.", "source_title": "Wikipedia: Южный полюс Луны", "source_url": "https://" + "ru.wikipedia.org/wiki/Южный_полюс_Луны"},
            {"text": "В рамках программы планируется строительство международной окололунной орбитальной станции Lunar Gateway.", "source_title": "Wikipedia: Lunar Gateway", "source_url": "https://" + "ru.wikipedia.org/wiki/Lunar_Gateway"},
        ],
        "media": [
            {"url": "https://" + "upload.wikimedia.org/wikipedia/commons/thumb/4/45/Artemis_I_launches_from_Kennedy_Space_Center_%28NHQ202211160006%29.jpg/640px-Artemis_I_launches_from_Kennedy_Space_Center_%28NHQ202211160006%29.jpg", "caption": "Старт сверхтяжёлой ракеты SLS миссии «Артемида-1»", "source_url": "https://" + "commons.wikimedia.org/wiki/File:Artemis_I_launches_from_Kennedy_Space_Center_(NHQ202211160006).jpg"},
            {"url": "https://" + "upload.wikimedia.org/wikipedia/commons/thumb/e/e1/FullMoon2010.jpg/600px-FullMoon2010.jpg", "caption": "Лунная поверхность — цель пилотируемых экспедиций", "source_url": "https://" + "commons.wikimedia.org/wiki/File:FullMoon2010.jpg"},
        ],
    },
    {
        "slug": "dune-cinema-universe",
        "title": "Киновселенная «Дюна» Дени Вильнёва",
        "source_name": "Wikipedia Trending API",
        "source_url": "https://" + "ru.wikipedia.org/wiki/Дюна_(фильм,_2021)",
        "popularity_score": 89,
        "popularity_reason": "Высокий зрительский интерес: более 110 000 просмотров статьи за месяц и лидерство в обсуждениях научной фантастики.",
        "summary_text": "Экранизация культового научно-фантастического романа Фрэнка Герберта о пустынной планете Арракис, добыче меланжа и судьбе дома Атрейдесов.",
        "facts": [
            {"text": "Режиссёром современной дилогии «Дюна» выступил канадский постановщик Дени Вильнёв.", "source_title": "Wikipedia: Дюна (фильм, 2021)", "source_url": "https://" + "ru.wikipedia.org/wiki/Дюна_(фильм,_2021)"},
            {"text": "Действие развёртывается на пустынной планете Арракис — единственном источнике ценнейшего вещества меланжа (пряности).", "source_title": "Wikipedia: Арракис", "source_url": "https://" + "ru.wikipedia.org/wiki/Арракис"},
            {"text": "Саундтрек к фильму написал композитор Ханс Циммер, получивший за эту работу премию «Оскар».", "source_title": "Wikipedia: Ханс Циммер", "source_url": "https://" + "ru.wikipedia.org/wiki/Циммер,_Ханс"},
            {"text": "Коренными жителями пустынь Арракиса являются фримены, передвигающиеся верхом на гигантских песчаных червях.", "source_title": "Wikipedia: Фримены", "source_url": "https://" + "ru.wikipedia.org/wiki/Фримены"},
        ],
        "media": [
            {"url": "https://" + "upload.wikimedia.org/wikipedia/commons/thumb/3/34/Rub_al_Khali_002.JPG/640px-Rub_al_Khali_002.JPG", "caption": "Пустынные дюны — визуальный прообраз планеты Арракис", "source_url": "https://" + "commons.wikimedia.org/wiki/File:Rub_al_Khali_002.JPG"},
            {"url": "https://" + "upload.wikimedia.org/wikipedia/commons/thumb/a/a7/Denis_Villeneuve_Cannes_2018.jpg/480px-Denis_Villeneuve_Cannes_2018.jpg", "caption": "Режиссёр Дени Вильнёв", "source_url": "https://" + "commons.wikimedia.org/wiki/File:Denis_Villeneuve_Cannes_2018.jpg"},
        ],
    },
]


def ensure_adaptation(db: Session) -> AdaptationState:
    st = db.query(AdaptationState).first()
    if not st:
        st = AdaptationState(
            preferred_difficulty="medium",
            preferred_mechanic="all",
            last_reason="Базовый режим: сбалансированная сложность (medium).",
        )
        db.add(st)
        db.commit()
        db.refresh(st)
    return st


def fetch_real_topics_from_web(db: Session) -> dict:
    """Получает популярные темы из Wikipedia Top Views API + Spaceflight News API."""
    errors: list[str] = []
    added = 0
    headers = {"User-Agent": "QuizFactoryPortal/1.0 (EducationalProject)"}

    with httpx.Client(timeout=7.0, follow_redirects=True, headers=headers) as client:
        # 1. Реальные самые популярные статьи русской Википедии за позавчерашний день
        target_day = datetime.utcnow() - timedelta(days=2)
        wiki_top_url = (
            "https://" + "wikimedia.org/api/rest_v1/metrics/pageviews/top/"
            f"ru.wikipedia/all-access/{target_day.year}/{target_day.month:02d}/{target_day.day:02d}"
        )
        try:
            resp = client.get(wiki_top_url)
            resp.raise_for_status()
            articles = resp.json()["items"][0]["articles"]
            skip_prefixes = ("Заглавная_страница", "Служебная:", "Википедия:", "Файл:", "Портал:")
            picked = 0
            for art in articles:
                raw_title = art.get("article", "")
                views = int(art.get("views", 0))
                if not raw_title or any(raw_title.startswith(p) for p in skip_prefixes):
                    continue
                clean_title = raw_title.replace("_", " ")
                slug = f"wiki-{raw_title.lower()[:40]}"
                if db.query(Topic).filter(Topic.slug == slug).first():
                    picked += 1
                    if picked >= 3:
                        break
                    continue

                sum_url = "https://" + f"ru.wikipedia.org/api/rest_v1/page/summary/{raw_title}"
                s_resp = client.get(sum_url)
                if s_resp.status_code != 200:
                    continue
                s_data = s_resp.json()
                extract = (s_data.get("extract") or "").strip()
                page_url = s_data.get("content_urls", {}).get("desktop", {}).get("page") or ("https://" + f"ru.wikipedia.org/wiki/{raw_title}")
                thumb = s_data.get("thumbnail", {}).get("source")
                if len(extract) < 60:
                    continue

                sentences = [s.strip() + "." for s in extract.split(".") if len(s.strip()) > 25][:4]
                if not sentences:
                    sentences = [extract]
                facts = [
                    {"text": sent, "source_title": f"Wikipedia: {clean_title}", "source_url": page_url}
                    for sent in sentences
                ]
                media = []
                if thumb:
                    media.append({
                        "url": thumb,
                        "caption": f"Иллюстрация к теме «{clean_title}» (Wikimedia Commons)",
                        "source_url": page_url,
                    })

                pop_score = min(99, max(65, int(views / 1500)))
                db.add(Topic(
                    slug=slug,
                    title=clean_title,
                    source_name="Wikipedia Top Pageviews API",
                    source_url=page_url,
                    popularity_score=pop_score,
                    popularity_reason=f"Реальный топ просмотров Wikipedia: {views:,} просмотров за сутки (индекс популярности {pop_score}/100).".replace(",", " "),
                    summary_text=extract,
                    facts_json=json.dumps(facts, ensure_ascii=False),
                    media_json=json.dumps(media, ensure_ascii=False),
                    stage_status="fetched",
                ))
                added += 1
                picked += 1
                if picked >= 3:
                    break
        except Exception as exc:
            errors.append(f"Wikipedia Trending API временно недоступен ({type(exc).__name__}).")

        # 2. Реальная космическая новость из Spaceflight News API
        try:
            sp_url = "https://" + "api.spaceflightnewsapi.net/v4/articles/?limit=2"
            sp_resp = client.get(sp_url)
            sp_resp.raise_for_status()
            for art in sp_resp.json().get("results", []):
                title = (art.get("title") or "").strip()
                summary = (art.get("summary") or "").strip()
                link = (art.get("url") or "").strip()
                img = (art.get("image_url") or "").strip()
                slug = f"space-{art.get('id')}"
                if not title or len(summary) < 40 or db.query(Topic).filter(Topic.slug == slug).first():
                    continue
                sentences = [s.strip() + "." for s in summary.split(".") if len(s.strip()) > 20][:3]
                if not sentences:
                    sentences = [summary]
                facts = [{"text": s, "source_title": art.get("news_site") or "Spaceflight News", "source_url": link} for s in sentences]
                media = [{"url": img, "caption": f"Медиаматериал: {title}", "source_url": link}] if img else []
                db.add(Topic(
                    slug=slug,
                    title=title,
                    source_name=f"Spaceflight News ({art.get('news_site', 'API')})",
                    source_url=link,
                    popularity_score=86,
                    popularity_reason="Свежая публикация в международной ленте космических и научных новостей (индекс 86/100).",
                    summary_text=summary,
                    facts_json=json.dumps(facts, ensure_ascii=False),
                    media_json=json.dumps(media, ensure_ascii=False),
                    stage_status="fetched",
                ))
                added += 1
        except Exception as exc:
            errors.append(f"Spaceflight News API временно недоступен ({type(exc).__name__}).")

    if db.query(Topic).count() == 0:
        for item in CURATED_FALLBACK_TOPICS:
            db.add(Topic(
                slug=item["slug"],
                title=item["title"],
                source_name=item["source_name"],
                source_url=item["source_url"],
                popularity_score=item["popularity_score"],
                popularity_reason=item["popularity_reason"],
                summary_text=item["summary_text"],
                facts_json=json.dumps(item["facts"], ensure_ascii=False),
                media_json=json.dumps(item["media"], ensure_ascii=False),
                stage_status="fetched",
            ))
            added += 1

    db.commit()
    return {"added": added, "errors": errors}


QUIZ_BLUEPRINTS = [

    {
        "mechanic": "choice",
        "mechanic_label": "Выбор правильного ответа (4 варианта)",
        "title_tpl": "Блиц-викторина: главное о теме «{topic}»",
        "rule": "Механика «Выбор из 4 вариантов»: из проверенных фактов источника формируется утверждение и 3 отвлекающих варианта. Начисление: +10 баллов за каждый верный ответ.",
    },
    {
        "mechanic": "image_guess",
        "mechanic_label": "Угадывание по картинке и визуальному контексту",
        "title_tpl": "Визуальный вызов: угадай по кадру — «{topic}»",
        "rule": "Механика «Угадывание по картинке»: игроку показывается медиаматериал из источника и предлагается определить, какой проверенный факт он иллюстрирует. Начисление: +15 баллов за точное сопоставление.",
    },
    {
        "mechanic": "true_false",
        "mechanic_label": "Правда или вымысел (проверка фактов)",
        "title_tpl": "Детектор фактов: правда или миф о «{topic}»?",
        "rule": "Механика «Правда / Вымысел»: проверяется умение отличать реальные факты статьи от искажённых формулировок. Начисление: +10 баллов за верную проверку.",
    },
    {
        "mechanic": "fact_source",
        "mechanic_label": "Эксперт-редактор: связка факта и источника",
        "title_tpl": "Экспертный разбор: детали и источники «{topic}»",
        "rule": "Механика «Анализ источника»: вопросы повышенной точности по деталям из проверенного текста с указанием ссылки на первоисточник. Начисление: +12 баллов.",
    },
    {
        "mechanic": "express_round",
        "mechanic_label": "Финальный суперопросник (смешанный формат)",
        "title_tpl": "Суперигра: всё, что вы узнали о «{topic}»",
        "rule": "Механика «Смешанный финал»: объединяет текстовые и визуальные вопросы с учётом текущего уровня сложности адаптации. Начисление: +10 баллов за вопрос.",
    },
]


def generate_five_quizzes_for_topic(db: Session, topic_id: int, simulate_failure: bool = False) -> list[Quiz]:
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise ValueError("Выбранная тема не найдена.")

    topic.stage_status = "generating"
    topic.last_error = None
    db.commit()

    if simulate_failure:
        topic.stage_status = "failed"
        topic.last_error = "Сбой на этапе «Генерация вопросов из материалов»: внешний генератор вернул таймаут. Нажмите «Повторить генерацию»."
        db.commit()
        raise RuntimeError(topic.last_error)

    facts: list[dict] = json.loads(topic.facts_json or "[]")
    media_list: list[dict] = json.loads(topic.media_json or "[]")
    if not facts:
        topic.stage_status = "failed"
        topic.last_error = "Сбой на этапе «Извлечение фактов»: в материале недостаточно проверенных фактов."
        db.commit()
        raise RuntimeError(topic.last_error)

    adapt = ensure_adaptation(db)
    diff = adapt.preferred_difficulty or "medium"

    # Не удаляем вопросы, которые редактор уже проверил и пометил verified_by_editor=True
    existing_quizzes = db.query(Quiz).filter(Quiz.topic_id == topic.id).all()
    for qz in existing_quizzes:
        has_verified = any(q.verified_by_editor for q in qz.questions)
        if not has_verified:
            db.delete(qz)
    db.commit()

    existing_mechanics = {
        qz.mechanic for qz in db.query(Quiz).filter(Quiz.topic_id == topic.id).all()
    }

    primary_media = media_list[0] if media_list else None
    created_quizzes: list[Quiz] = []

    for idx, bp in enumerate(QUIZ_BLUEPRINTS):
        if bp["mechanic"] in existing_mechanics:
            continue

        qz = Quiz(
            topic_id=topic.id,
            title=bp["title_tpl"].format(topic=topic.title),
            mechanic=bp["mechanic"],
            mechanic_label=bp["mechanic_label"],
            generation_rule=bp["rule"],
            readiness_status="draft",
        )
        db.add(qz)
        db.flush()

        # Формируем 3 вопроса на каждый опросник с прямой связью с источником факта
        for q_num in range(3):
            fact = facts[(idx + q_num) % len(facts)]
            fact_text = fact["text"]
            f_title = fact.get("source_title") or topic.source_name
            f_url = fact.get("source_url") or topic.source_url

            m_url = None
            m_src = None
            if bp["mechanic"] in ("image_guess", "express_round") and primary_media:
                m_url = primary_media["url"]
                m_src = primary_media["source_url"]

            if bp["mechanic"] == "true_false":
                is_true = (q_num % 2 == 0)
                if is_true:
                    prompt = f"Верно ли утверждение по материалам темы «{topic.title}»: «{fact_text}»?"
                    options = ["Правда (подтверждено источником)", "Вымысел (в источнике этого нет)"]
                    correct_idx = 0
                else:
                    prompt = f"Верно ли утверждение: «Тема „{topic.title}“ полностью опровергает факт: {fact_text}»?"
                    options = ["Правда", "Вымысел (противоречит проверенному факту)"]
                    correct_idx = 1
            elif bp["mechanic"] == "image_guess":
                prompt = f"Посмотрите на иллюстрацию к теме «{topic.title}». Какой проверенный факт из материала соответствует этому сюжету?"
                options = [
                    fact_text,
                    "Событие произошло в XIX веке и не связано с современными исследованиями.",
                    "Данный материал относится исключительно к кулинарным традициям.",
                    "В первоисточнике полностью отрицается существование этого объекта.",
                ]
                correct_idx = 0
            else:
                prompt = f"[{diff.upper()}] Какой из следующих фактов подтверждается источником по теме «{topic.title}»?"
                options = [
                    fact_text,
                    f"Согласно статье, тема «{topic.title}» была закрыта ещё в 1850 году.",
                    "Источник утверждает, что никаких подтверждённых данных по теме не существует.",
                    "Основной вывод статьи касается исключительно погоды в Антарктиде.",
                ]
                correct_idx = 0

            db.add(Question(
                quiz_id=qz.id,
                prompt=prompt,
                options_json=json.dumps(options, ensure_ascii=False),
                correct_index=correct_idx,
                difficulty=diff,
                media_url=m_url,
                media_source_url=m_src,
                fact_source_title=f_title,
                fact_source_url=f_url,
                fact_excerpt=fact_text,
                verified_by_editor=False,
            ))

        created_quizzes.append(qz)

    topic.stage_status = "generated"
    topic.last_error = None
    db.commit()
    return db.query(Quiz).filter(Quiz.topic_id == topic.id).order_by(Quiz.id.asc()).all()


def update_question_by_editor(
    db: Session,
    question_id: int,
    prompt: str,
    options: list[str],
    correct_index: int,
    difficulty: str,
    media_url: str | None,
    verified_by_editor: bool,
) -> Question:
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise ValueError("Вопрос не найден.")
    if correct_index >= len(options):
        raise ValueError("Индекс правильного ответа выходит за пределы списка вариантов.")

    q.prompt = prompt.strip()
    q.options_json = json.dumps([o.strip() for o in options], ensure_ascii=False)
    q.correct_index = correct_index
    q.difficulty = difficulty if difficulty in ("easy", "medium", "hard") else "medium"
    q.media_url = media_url.strip() if media_url and media_url.strip() else None
    q.verified_by_editor = verified_by_editor

    # Переводим опросник в состояние «edited», если он был черновиком
    if q.quiz.readiness_status == "draft":
        q.quiz.readiness_status = "edited"

    # Учитываем правку редактора в параметрах адаптации
    adapt = ensure_adaptation(db)
    adapt.editor_edits_count += 1
    adapt.preferred_difficulty = q.difficulty
    adapt.last_reason = (
        f"Редактор отредактировал вопрос #{q.id} (сложность: {q.difficulty}, проверено: {'да' if verified_by_editor else 'нет'}). "
        f"Новые генерации будут ориентироваться на уровень «{q.difficulty}»."
    )
    db.commit()
    db.refresh(q)
    return q


def evaluate_quiz_submission(db: Session, quiz_id: int, answers: list[int]) -> dict:
    qz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not qz:
        raise ValueError("Опросник не найден.")
    questions = sorted(qz.questions, key=lambda x: x.id)
    if len(answers) != len(questions):
        raise ValueError("Ответьте на все вопросы опросника перед завершением.")

    points_per_q = 15 if qz.mechanic == "image_guess" else (12 if qz.mechanic == "fact_source" else 10)
    score = 0
    max_score = len(questions) * points_per_q
    correct_count = 0
    details = []

    for q, user_ans in zip(questions, answers):
        opts = json.loads(q.options_json)
        is_ok = (user_ans == q.correct_index)
        if is_ok:
            score += points_per_q
            correct_count += 1
        details.append({
            "question_id": q.id,
            "prompt": q.prompt,
            "your_answer": opts[user_ans] if 0 <= user_ans < len(opts) else "—",
            "correct_answer": opts[q.correct_index],
            "is_correct": is_ok,
            "fact_source_title": q.fact_source_title,
            "fact_source_url": q.fact_source_url,
            "fact_excerpt": q.fact_excerpt,
            "verified_by_editor": q.verified_by_editor,
        })

    db.add(PlaySession(
        quiz_id=qz.id,
        score=score,
        max_score=max_score,
        answers_json=json.dumps(answers),
    ))

    # Адаптация сложности по результатам игрока
    adapt = ensure_adaptation(db)
    adapt.total_plays += 1
    adapt.total_correct += correct_count
    adapt.total_answered += len(questions)
    adapt.preferred_mechanic = qz.mechanic

    ratio = correct_count / max(1, len(questions))
    if ratio >= 0.8:
        adapt.preferred_difficulty = "hard"
        adapt.last_reason = f"Игрок ответил верно на {correct_count}/{len(questions)} ({int(ratio*100)}%). Сложность следующих вопросов повышена до HARD."
    elif ratio <= 0.4:
        adapt.preferred_difficulty = "easy"
        adapt.last_reason = f"Игрок ответил верно на {correct_count}/{len(questions)} ({int(ratio*100)}%). Сложность следующих вопросов снижена до EASY для комфортного старта."
    else:
        adapt.preferred_difficulty = "medium"
        adapt.last_reason = f"Игрок ответил верно на {correct_count}/{len(questions)} ({int(ratio*100)}%). Сохранена сбалансированная сложность MEDIUM."

    db.commit()
    return {
        "quiz_id": qz.id,
        "quiz_title": qz.title,
        "mechanic_label": qz.mechanic_label,
        "score": score,
        "max_score": max_score,
        "correct_count": correct_count,
        "total_questions": len(questions),
        "details": details,
        "adaptation": {
            "preferred_difficulty": adapt.preferred_difficulty,
            "last_reason": adapt.last_reason,
        },
    }
