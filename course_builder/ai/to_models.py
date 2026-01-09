from typing import Any, Dict

from course_builder.models import (
    Course, CourseMeta, Module, Item,
    QuizSpec, QuizQuestion
)


def course_json_to_models(data: Dict[str, Any]) -> Course:
    meta = data["meta"]
    course = Course(meta=CourseMeta(
        title=meta["title"],
        code=meta.get("code"),
        instructor=meta.get("instructor"),
        description=meta.get("description"),
    ))

    for m in data["modules"]:
        mod = Module(
            module_id=m["module_id"],
            name=m["name"],
            published=bool(m.get("published", True)),
            items=[]
        )

        for it in m.get("items", []):
            t = it["type"]

            if t == "quiz":
                qraw = it.get("quiz") or {}
                qspec = QuizSpec(
                    quiz_type=qraw.get("quiz_type", "classic"),
                    description_html=qraw.get("description_html", "<p></p>") or "<p></p>",
                    questions=[]
                )

                for q in (qraw.get("questions") or []):
                    qspec.questions.append(QuizQuestion(
                        question_type=q.get("question_type", "multiple_choice_question"),
                        question_name=q.get("question_name", "Question"),
                        question_text=q.get("question_text", "<p></p>"),
                        points_possible=float(q.get("points_possible", 1)),
                        answers=q.get("answers", []) or [],
                    ))

                mod.items.append(Item(
                    type="quiz",
                    title=it["title"],
                    published=bool(it.get("published", True)),
                    html=None,
                    quiz=qspec
                ))

            elif t == "assignment":
                mod.items.append(Item(
                    type="assignment",
                    title=it["title"],
                    published=bool(it.get("published", True)),
                    html=it.get("html") or "<p></p>",
                    points=it.get("points"),
                    due_in_days=it.get("due_in_days"),
                    submission_types=it.get("submission_types") or ["online_text_entry"],
                    quiz=None
                ))

            else:  # page
                mod.items.append(Item(
                    type="page",
                    title=it["title"],
                    published=bool(it.get("published", True)),
                    html=it.get("html") or "<p></p>",
                    quiz=None
                ))

        course.modules.append(mod)

    course.ensure_start_here()
    return course
