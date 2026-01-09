import json
from typing import List
from course_builder.models import Course, Item

class CanvasDSLNormalizer:
    def to_dsl(self, course: Course) -> str:
        lines: List[str] = []
        meta = course.meta

        lines.append(f"COURSE_TITLE: {meta.title}")
        lines.append(f"COURSE_CODE: {meta.code or ''}".rstrip())
        lines.append(f"INSTRUCTOR: {meta.instructor or ''}".rstrip())
        lines.append(f"DESCRIPTION: {meta.description or ''}".rstrip())
        lines.append("")

        for mod in course.modules:
            lines.append("MODULE:")
            lines.append(f"  id: {mod.module_id}")
            lines.append(f"  name: {mod.name}")
            lines.append(f"  publish: {str(bool(mod.published)).lower()}")
            lines.append("---")

            for it in mod.items:
                if it.type == "page":
                    lines += self._page_block(mod.module_id, it)
                elif it.type == "assignment":
                    lines += self._assignment_block(mod.module_id, it)
                elif it.type == "quiz":
                    lines += self._quiz_block(mod.module_id, it)
                else:
                    # ignore unknowns
                    continue
                lines.append("---")

        # remove last separator if present
        if lines and lines[-1] == "---":
            lines.pop()

        return "\n".join(lines).strip() + "\n"

    def _page_block(self, module_id: str, it: Item) -> List[str]:
        body = it.html or "<p></p>"
        return [
            "PAGE:",
            f"  module_id: {module_id}",
            f"  title: {it.title}",
            f"  published: {str(bool(it.published)).lower()}",
            "  body_html: |",
            *[f"    {ln}" for ln in body.splitlines() or ["<p></p>"]],
        ]

    def _assignment_block(self, module_id: str, it: Item) -> List[str]:
        desc = it.html or "<p></p>"
        submission_types = it.submission_types or ["online_text_entry"]
        return [
            "ASSIGNMENT:",
            f"  module_id: {module_id}",
            f"  name: {it.title}",
            f"  published: {str(bool(it.published)).lower()}",
            f"  points: {it.points if it.points is not None else ''}".rstrip(),
            f"  due_in_days: {it.due_in_days if it.due_in_days is not None else ''}".rstrip(),
            f"  submission_types: {json.dumps(submission_types)}",
            "  description_html: |",
            *[f"    {ln}" for ln in desc.splitlines() or ["<p></p>"]],
        ]

    def _quiz_block(self, module_id: str, it: Item) -> List[str]:
        quiz = it.quiz
        if quiz is None:
            # empty quiz shell
            return [
                "QUIZ:",
                f"  module_id: {module_id}",
                f"  title: {it.title}",
                f"  published: {str(bool(it.published)).lower()}",
                "  quiz_type: classic",
                "  description_html: |",
                "    <p></p>",
                "  questions_json: |",
                "    []",
            ]

        questions_json = json.dumps([
            {
                "question_type": q.question_type,
                "question_name": q.question_name,
                "question_text": q.question_text,
                "points_possible": q.points_possible,
                "answers": q.answers,
            }
            for q in quiz.questions
        ], ensure_ascii=False)

        return [
            "QUIZ:",
            f"  module_id: {module_id}",
            f"  title: {it.title}",
            f"  published: {str(bool(it.published)).lower()}",
            f"  quiz_type: {quiz.quiz_type}",
            "  description_html: |",
            *[f"    {ln}" for ln in (quiz.description_html or "<p></p>").splitlines() or ["<p></p>"]],
            "  questions_json: |",
            *[f"    {ln}" for ln in questions_json.splitlines() or ["[]"]],
        ]
