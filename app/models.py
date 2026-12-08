from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String, unique=True, index=True, nullable=False)
    title = Column(String, nullable=False)
    source_name = Column(String, nullable=False)
    source_url = Column(String, nullable=False)
    popularity_score = Column(Integer, default=0)
    popularity_reason = Column(Text, nullable=False)
    summary_text = Column(Text, nullable=False)
    facts_json = Column(Text, default="[]")
    media_json = Column(Text, default="[]")
    stage_status = Column(String, default="fetched")  # fetched | generating | generated | failed
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    quizzes = relationship("Quiz", back_populates="topic", cascade="all, delete-orphan")


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False)
    title = Column(String, nullable=False)
    mechanic = Column(String, nullable=False)  # choice | image_guess | true_false | fact_source | timeline_order
    mechanic_label = Column(String, nullable=False)
    generation_rule = Column(Text, nullable=False)
    readiness_status = Column(String, default="draft")  # draft | edited | ready
    created_at = Column(DateTime, default=datetime.utcnow)

    topic = relationship("Topic", back_populates="quizzes")
    questions = relationship("Question", back_populates="quiz", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    prompt = Column(Text, nullable=False)
    options_json = Column(Text, nullable=False)
    correct_index = Column(Integer, nullable=False)
    difficulty = Column(String, default="medium")  # easy | medium | hard
    media_url = Column(String, nullable=True)
    media_source_url = Column(String, nullable=True)
    fact_source_title = Column(String, nullable=False)
    fact_source_url = Column(String, nullable=False)
    fact_excerpt = Column(Text, nullable=False)
    verified_by_editor = Column(Boolean, default=False)

    quiz = relationship("Quiz", back_populates="questions")


class PlaySession(Base):
    __tablename__ = "play_sessions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    score = Column(Integer, default=0)
    max_score = Column(Integer, default=0)
    answers_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)


class AdaptationState(Base):
    __tablename__ = "adaptation_state"

    id = Column(Integer, primary_key=True, index=True)
    preferred_difficulty = Column(String, default="medium")  # easy | medium | hard
    preferred_mechanic = Column(String, default="all")
    total_plays = Column(Integer, default=0)
    total_correct = Column(Integer, default=0)
    total_answered = Column(Integer, default=0)
    editor_edits_count = Column(Integer, default=0)
    last_reason = Column(Text, default="Базовый режим: сбалансированная сложность (medium).")
