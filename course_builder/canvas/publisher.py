from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Any, Optional

import requests

from course_builder.planning.action_plan import Action
from course_builder.canvas.exceptions import CanvasPublishError

from canvasapi import Canvas


@dataclass
class PublishResult:
    module_map: Dict[str, int]
    page_url_map: Dict[Tuple[str, str], str]
    assignment_id_map: Dict[Tuple[str, str], int]
    quiz_id_map: Dict[Tuple[str, str], int]
    logs: List[Dict[str, Any]]


class CanvasPublisher:
    """
    Publishes modules/pages/assignments/quizzes to Canvas.
    - Modules/pages/assignments: via canvasapi
    - Quizzes + questions: via REST endpoints (most consistent)
    """

    def __init__(self, api_url: str, token: str, course_id: int, tz_hours: int = 2):
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.course_id = course_id
        self.tz_hours = tz_hours

        self.canvas = Canvas(self.api_url, self.token)
        self.course = self.canvas.get_course(course_id)

        # maps
        self.module_map: Dict[str, int] = {}
        self.module_obj_map: Dict[str, Any] = {}

        self.page_url_map: Dict[Tuple[str, str], str] = {}
        self.assignment_id_map: Dict[Tuple[str, str], int] = {}
        self.quiz_id_map: Dict[Tuple[str, str], int] = {}

        self.logs: List[Dict[str, Any]] = []

        self._http = requests.Session()
        self._http.headers.update({"Authorization": f"Bearer {self.token}"})

    def publish(self, actions: List[Action]) -> PublishResult:
        for a in actions:
            t = a.type
            p = a.payload

            if t == "create_module":
                self._create_module(p)
            elif t == "create_page":
                self._create_page(p)
            elif t == "create_assignment":
                self._create_assignment(p)
            elif t == "create_quiz":
                self._create_quiz(p)
            elif t == "create_quiz_questions":
                self._create_quiz_questions(p)
            elif t == "add_to_module":
                self._add_to_module(p)
            else:
                raise CanvasPublishError(f"Unknown action type: {t}")

        return PublishResult(
            module_map=self.module_map,
            page_url_map=self.page_url_map,
            assignment_id_map=self.assignment_id_map,
            quiz_id_map=self.quiz_id_map,
            logs=self.logs,
        )

    # -------------------------
    # Canvasapi: modules/pages/assignments
    # -------------------------
    def _create_module(self, p: Dict[str, Any]) -> None:
        mod = self.course.create_module(module={"name": p["name"]})
        self.module_map[p["module_id"]] = mod.id
        self.module_obj_map[p["module_id"]] = mod
        self.logs.append({"action": "create_module", "module_id": p["module_id"], "canvas_module_id": mod.id, "name": p["name"]})

    def _create_page(self, p: Dict[str, Any]) -> None:
        page = self.course.create_page(wiki_page={
            "title": p["title"],
            "body": p["body_html"],
            "published": p.get("published", True),
        })
        self.page_url_map[(p["module_id"], p["title"])] = page.url
        self.logs.append({"action": "create_page", "module_id": p["module_id"], "title": p["title"], "page_url": page.url})

    def _create_assignment(self, p: Dict[str, Any]) -> None:
        payload: Dict[str, Any] = {
            "name": p["name"],
            "description": p.get("description_html", "<p></p>"),
            "published": p.get("published", True),
            "submission_types": p.get("submission_types", ["online_text_entry"]),
        }
        if p.get("points") is not None:
            payload["points_possible"] = p["points"]
        if p.get("due_in_days") is not None:
            payload["due_at"] = self._iso_due_from_days(int(p["due_in_days"]))

        a = self.course.create_assignment(assignment=payload)
        self.assignment_id_map[(p["module_id"], p["name"])] = a.id
        self.logs.append({"action": "create_assignment", "module_id": p["module_id"], "name": p["name"], "assignment_id": a.id})

    # -------------------------
    # REST: quizzes + questions (Classic Quizzes)
    # -------------------------
    def _create_quiz(self, p: Dict[str, Any]) -> None:
        if p.get("quiz_type", "classic") != "classic":
            raise CanvasPublishError("MVP supports only classic quizzes for now.")

        url = f"{self.api_url}/api/v1/courses/{self.course_id}/quizzes"
        # Canvas expects nested quiz[...] params (form-encoded works well)
        data = {
            "quiz[title]": p["title"],
            "quiz[description]": p.get("description_html", "<p></p>"),
            "quiz[published]": "true" if p.get("published", True) else "false",
            "quiz[quiz_type]": "assignment",  # typical classic quiz type in Canvas
        }
        r = self._http.post(url, data=data, timeout=60)
        if r.status_code >= 300:
            raise CanvasPublishError(f"Create quiz failed: {r.status_code} {r.text}")

        quiz = r.json()
        quiz_id = quiz["id"]
        self.quiz_id_map[(p["module_id"], p["title"])] = quiz_id

        self.logs.append({"action": "create_quiz", "module_id": p["module_id"], "title": p["title"], "quiz_id": quiz_id})

    def _create_quiz_questions(self, p: Dict[str, Any]) -> None:
        key = (p["module_id"], p["quiz_title"])
        if key not in self.quiz_id_map:
            raise CanvasPublishError(f"Quiz not created yet: module_id='{p['module_id']}', title='{p['quiz_title']}'")

        quiz_id = self.quiz_id_map[key]
        url = f"{self.api_url}/api/v1/courses/{self.course_id}/quizzes/{quiz_id}/questions"

        questions = p.get("questions", [])
        if not isinstance(questions, list):
            raise CanvasPublishError("questions must be a list")

        for q in questions:
            # Canvas expects question[...] params
            data = {
                "question[question_name]": q.get("question_name", q.get("question_text", "Question")),
                "question[question_text]": q.get("question_text", "<p></p>"),
                "question[question_type]": q.get("question_type", "multiple_choice_question"),
                "question[points_possible]": q.get("points_possible", 1),
            }

            answers = q.get("answers", [])
            # Answers are typically provided as question[answers][i][text], question[answers][i][weight]
            # We'll expand into the form payload.
            for i, a in enumerate(answers):
                data[f"question[answers][{i}][text]"] = a.get("text", "")
                data[f"question[answers][{i}][weight]"] = a.get("weight", 0)

            r = self._http.post(url, data=data, timeout=60)
            if r.status_code >= 300:
                raise CanvasPublishError(f"Create quiz question failed: {r.status_code} {r.text}")

            created = r.json()
            self.logs.append({"action": "create_quiz_question", "quiz_id": quiz_id, "question_id": created.get("id")})

    # -------------------------
    # Module item: add Page / Assignment / Quiz
    # -------------------------
    def _add_to_module(self, p: Dict[str, Any]) -> None:
        mid = p["module_id"]
        module_obj = self._get_module_obj(mid)

        t = p["item_type"]

        if t == "Page":
            title = p["ref"]["page_title"]
            key = (mid, title)
            if key not in self.page_url_map:
                raise CanvasPublishError(f"Page not created yet: {title}")
            page_url = self.page_url_map[key]

            mi = module_obj.create_module_item(module_item={
                "type": "Page",
                "title": title,
                "page_url": page_url,
            })
            self.logs.append({"action": "add_to_module", "module_id": mid, "item_type": "Page", "title": title, "module_item_id": mi.id})

        elif t == "Assignment":
            name = p["ref"]["assignment_name"]
            key = (mid, name)
            if key not in self.assignment_id_map:
                raise CanvasPublishError(f"Assignment not created yet: {name}")
            assignment_id = self.assignment_id_map[key]

            mi = module_obj.create_module_item(module_item={
                "type": "Assignment",
                "content_id": assignment_id,
            })
            self.logs.append({"action": "add_to_module", "module_id": mid, "item_type": "Assignment", "name": name, "module_item_id": mi.id})

        elif t == "Quiz":
            title = p["ref"]["quiz_title"]
            key = (mid, title)
            if key not in self.quiz_id_map:
                raise CanvasPublishError(f"Quiz not created yet: {title}")
            quiz_id = self.quiz_id_map[key]

            mi = module_obj.create_module_item(module_item={
                "type": "Quiz",
                "content_id": quiz_id,
                "title": title,
            })
            self.logs.append({"action": "add_to_module", "module_id": mid, "item_type": "Quiz", "title": title, "module_item_id": mi.id})

        else:
            raise CanvasPublishError(f"Unsupported module item type: {t}")

    def _get_module_obj(self, module_id: str) -> Any:
        if module_id in self.module_obj_map:
            return self.module_obj_map[module_id]
        if module_id not in self.module_map:
            raise CanvasPublishError(f"Module not created yet: {module_id}")

        obj = self.course.get_module(self.module_map[module_id])
        self.module_obj_map[module_id] = obj
        return obj

    def _iso_due_from_days(self, days: int) -> str:
        tz = timezone(timedelta(hours=self.tz_hours))
        due = datetime.now(tz) + timedelta(days=days)
        due = due.replace(hour=23, minute=59, second=0, microsecond=0)
        return due.isoformat()
