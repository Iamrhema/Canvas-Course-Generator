import re
from typing import Any, Dict, List, Tuple


def _is_slug(s: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s or ""))


def validate_course_json(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validates the canonical JSON contract produced by AI.
    Returns: (ok, errors)
    """
    errors: List[str] = []

    if not isinstance(data, dict):
        return False, ["Root must be a JSON object"]

    # meta
    meta = data.get("meta")
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
    else:
        if not isinstance(meta.get("title"), str) or not meta.get("title"):
            errors.append("meta.title must be a non-empty string")
        for k in ("code", "instructor", "description"):
            v = meta.get(k)
            if v is not None and not isinstance(v, str):
                errors.append(f"meta.{k} must be string or null")

    # modules
    modules = data.get("modules")
    if not isinstance(modules, list) or not modules:
        errors.append("modules must be a non-empty list")
        return False, errors

    seen_module_ids = set()

    for i, m in enumerate(modules):
        if not isinstance(m, dict):
            errors.append(f"modules[{i}] must be an object")
            continue

        mid = m.get("module_id")
        name = m.get("name")
        published = m.get("published")

        if not isinstance(mid, str) or not _is_slug(mid):
            errors.append(f"modules[{i}].module_id must be a slug string (lowercase-hyphen)")
        else:
            if mid in seen_module_ids:
                errors.append(f"Duplicate module_id: {mid}")
            seen_module_ids.add(mid)

        if not isinstance(name, str) or not name:
            errors.append(f"modules[{i}].name must be a non-empty string")

        if not isinstance(published, bool):
            errors.append(f"modules[{i}].published must be boolean")

        items = m.get("items")
        if not isinstance(items, list):
            errors.append(f"modules[{i}].items must be a list")
            continue

        for j, it in enumerate(items):
            if not isinstance(it, dict):
                errors.append(f"modules[{i}].items[{j}] must be an object")
                continue

            t = it.get("type")
            if t not in ("page", "assignment", "quiz"):
                errors.append(f"modules[{i}].items[{j}].type must be page|assignment|quiz")
                continue

            title = it.get("title")
            if not isinstance(title, str) or not title:
                errors.append(f"modules[{i}].items[{j}].title must be non-empty string")

            pub = it.get("published")
            if not isinstance(pub, bool):
                errors.append(f"modules[{i}].items[{j}].published must be boolean")

            html = it.get("html", None)
            points = it.get("points", None)
            due_in_days = it.get("due_in_days", None)
            submission_types = it.get("submission_types", None)
            quiz = it.get("quiz", None)

            # type-dependent rules
            if t == "quiz":
                # html must be null or missing
                if html is not None:
                    errors.append(f"modules[{i}].items[{j}].html must be null for quiz items")
                # quiz object required
                if quiz is None or not isinstance(quiz, dict):
                    errors.append(f"modules[{i}].items[{j}].quiz must be an object for quiz items")
                else:
                    qt = quiz.get("quiz_type", "classic")
                    if qt != "classic":
                        errors.append(f"modules[{i}].items[{j}].quiz.quiz_type must be 'classic' (MVP)")
                    desc = quiz.get("description_html", "")
                    if desc is not None and not isinstance(desc, str):
                        errors.append(f"modules[{i}].items[{j}].quiz.description_html must be string")

                    questions = quiz.get("questions", [])
                    if not isinstance(questions, list):
                        errors.append(f"modules[{i}].items[{j}].quiz.questions must be a list")
                    else:
                        for qk, q in enumerate(questions):
                            if not isinstance(q, dict):
                                errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}] must be object")
                                continue
                            for req in ("question_type", "question_name", "question_text"):
                                if req not in q or not isinstance(q[req], str) or not q[req]:
                                    errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].{req} must be non-empty string")

                            pts = q.get("points_possible", 1)
                            if not isinstance(pts, (int, float)):
                                errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].points_possible must be number")

                            answers = q.get("answers", [])
                            if not isinstance(answers, list):
                                errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].answers must be list")
                            else:
                                for ak, a in enumerate(answers):
                                    if not isinstance(a, dict):
                                        errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].answers[{ak}] must be object")
                                        continue
                                    if not isinstance(a.get("text"), str):
                                        errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].answers[{ak}].text must be string")
                                    if not isinstance(a.get("weight"), (int, float)):
                                        errors.append(f"modules[{i}].items[{j}].quiz.questions[{qk}].answers[{ak}].weight must be number")

                # quiz items must not carry assignment fields
                if points is not None or due_in_days is not None or submission_types is not None:
                    errors.append(f"modules[{i}].items[{j}] quiz must not include points/due_in_days/submission_types")

            else:
                # page/assignment
                if html is not None and not isinstance(html, str):
                    errors.append(f"modules[{i}].items[{j}].html must be string or null")

                # quiz must be null for non-quiz items
                if quiz is not None:
                    errors.append(f"modules[{i}].items[{j}].quiz must be null for non-quiz items")

                if t == "assignment":
                    if points is not None and not isinstance(points, (int, float)):
                        errors.append(f"modules[{i}].items[{j}].points must be number or null")
                    if due_in_days is not None and not isinstance(due_in_days, int):
                        errors.append(f"modules[{i}].items[{j}].due_in_days must be integer or null")
                    if submission_types is not None:
                        if not (isinstance(submission_types, list) and all(isinstance(x, str) for x in submission_types)):
                            errors.append(f"modules[{i}].items[{j}].submission_types must be list[str] or null")
                else:
                    # page must not include assignment-only fields
                    if points is not None or due_in_days is not None or submission_types is not None:
                        errors.append(f"modules[{i}].items[{j}] page must not include points/due_in_days/submission_types")

    return (len(errors) == 0), errors
