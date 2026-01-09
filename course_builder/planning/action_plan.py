from dataclasses import dataclass
from typing import Any, Dict, List
from course_builder.storyboard.dsl_parser import Block

@dataclass
class Action:
    type: str
    payload: Dict[str, Any]

class ActionPlanBuilder:
    """
    Turns DSL blocks into a publishable action list.
    """

    def build(self, blocks: List[Block]) -> List[Action]:
        actions: List[Action] = []

        for b in blocks:
            if b.kind == "MODULE":
                actions.append(Action("create_module", {
                    "module_id": b.payload["id"],
                    "name": b.payload["name"],
                    "published": bool(b.payload.get("publish", True)),
                }))

            elif b.kind == "PAGE":
                actions.append(Action("create_page", {
                    "module_id": b.payload["module_id"],
                    "title": b.payload["title"],
                    "body_html": b.payload.get("body_html", "<p></p>"),
                    "published": bool(b.payload.get("published", True)),
                }))
                actions.append(Action("add_to_module", {
                    "module_id": b.payload["module_id"],
                    "item_type": "Page",
                    "ref": {"page_title": b.payload["title"]},
                }))

            elif b.kind == "ASSIGNMENT":
                actions.append(Action("create_assignment", {
                    "module_id": b.payload["module_id"],
                    "name": b.payload["name"],
                    "description_html": b.payload.get("description_html", "<p></p>"),
                    "points": b.payload.get("points"),
                    "due_in_days": b.payload.get("due_in_days"),
                    "submission_types": b.payload.get("submission_types", ["online_text_entry"]),
                    "published": bool(b.payload.get("published", True)),
                }))
                actions.append(Action("add_to_module", {
                    "module_id": b.payload["module_id"],
                    "item_type": "Assignment",
                    "ref": {"assignment_name": b.payload["name"]},
                }))

            elif b.kind == "QUIZ":
                actions.append(Action("create_quiz", {
                    "module_id": b.payload["module_id"],
                    "title": b.payload["title"],
                    "published": bool(b.payload.get("published", True)),
                    "quiz_type": b.payload.get("quiz_type", "classic"),
                    "description_html": b.payload.get("description_html", "<p></p>"),
                }))
                actions.append(Action("create_quiz_questions", {
                    "module_id": b.payload["module_id"],
                    "quiz_title": b.payload["title"],
                    "questions": b.payload.get("questions_json", []),
                }))
                actions.append(Action("add_to_module", {
                    "module_id": b.payload["module_id"],
                    "item_type": "Quiz",
                    "ref": {"quiz_title": b.payload["title"]},
                }))

            else:
                # ignore unknown blocks
                continue

        return actions
