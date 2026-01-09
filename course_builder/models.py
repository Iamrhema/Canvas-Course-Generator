from dataclasses import dataclass, field
from typing import List, Optional, Literal, Dict, Any

ItemType = Literal["page", "assignment", "quiz"]

@dataclass
class CourseMeta:
    title: str
    code: Optional[str] = None
    instructor: Optional[str] = None
    description: Optional[str] = None

@dataclass
class QuizQuestion:
    question_type: str  # e.g. "multiple_choice_question"
    question_name: str
    question_text: str  # HTML allowed
    points_possible: float = 1.0
    answers: List[Dict[str, Any]] = field(default_factory=list)  # [{"text": "...", "weight": 100}, ...]

@dataclass
class QuizSpec:
    quiz_type: str = "classic"  # MVP: only "classic"
    description_html: str = ""
    questions: List[QuizQuestion] = field(default_factory=list)

@dataclass
class Item:
    type: ItemType
    title: str
    published: bool = True

    # For page/assignment
    html: Optional[str] = None

    # Assignment-only
    points: Optional[float] = None
    due_in_days: Optional[int] = None
    submission_types: Optional[List[str]] = None

    # Quiz-only
    quiz: Optional[QuizSpec] = None

@dataclass
class Module:
    module_id: str
    name: str
    published: bool = True
    items: List[Item] = field(default_factory=list)

@dataclass
class Course:
    meta: CourseMeta
    modules: List[Module] = field(default_factory=list)

    def ensure_start_here(self) -> None:
        if not any(m.module_id == "start-here" for m in self.modules):
            self.modules.insert(0, Module(module_id="start-here", name="Start Here", published=True))
