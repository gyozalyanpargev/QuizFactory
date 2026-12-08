from pydantic import BaseModel, Field


class GenerateQuizzesRequest(BaseModel):
    topic_id: int
    simulate_failure: bool = False


class QuestionUpdateRequest(BaseModel):
    prompt: str = Field(..., min_length=3)
    options: list[str] = Field(..., min_length=2, max_length=6)
    correct_index: int = Field(..., ge=0, le=5)
    difficulty: str = Field(default="medium")
    media_url: str | None = None
    verified_by_editor: bool = True


class QuizStatusRequest(BaseModel):
    readiness_status: str  # draft | edited | ready


class SubmitPlayRequest(BaseModel):
    quiz_id: int
    answers: list[int]
