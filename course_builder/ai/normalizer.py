import json
from typing import Any, Dict

from course_builder.ai.validator import validate_course_json


SYSTEM_PROMPT = """You are CanvasCourseNormalizer.

Goal:
Convert ANY course storyboard text (in any style/format) into a strict JSON object used to create Canvas content.

Output rules (non-negotiable):
- Output MUST be valid JSON only (no markdown, no commentary).
- Output MUST match this schema EXACTLY:

{
  "meta": {"title": string, "code": string|null, "instructor": string|null, "description": string|null},
  "modules": [
    {"module_id": string, "name": string, "published": boolean,
     "items": [
       {
         "type": "page"|"assignment"|"quiz",
         "title": string,
         "published": boolean,

         "html": string|null,

         "points": number|null,
         "due_in_days": integer|null,
         "submission_types": array<string>|null,

         "quiz": {
           "quiz_type": "classic",
           "description_html": string,
           "questions": [
             {
               "question_type": "multiple_choice_question",
               "question_name": string,
               "question_text": string,
               "points_possible": number,
               "answers": [{"text": string, "weight": number}]
             }
           ]
         }|null
       }
     ]
    }
  ]
}

Interpretation rules:
- Do NOT invent content. If missing, use null, empty strings, or empty lists.
- If the storyboard has no clear modules, derive modules from headings without adding new topics.
- module_id must be unique slug: lowercase letters/numbers and hyphens only.
- Convert content to simple HTML (<h1>/<h2>/<p>/<ul>/<ol><li>).
- Only create quiz questions if the storyboard clearly includes them.
- If it mentions a quiz but no questions are given, create quiz with questions: [].
- Return JSON only.
"""


class AINormalizer:
    def __init__(self, grok_client):
        self.grok_client = grok_client

    def normalize(self, storyboard_text: str) -> Dict[str, Any]:
        user_prompt = f"""Normalize the following storyboard into the strict JSON schema.

STORYBOARD:
<<<
{storyboard_text}
>>>

Return ONLY valid JSON.
"""
        raw = self.grok_client.chat(system_prompt=SYSTEM_PROMPT, user_prompt=user_prompt).strip()

        # If the model accidentally wraps JSON in code fences, strip them safely
        if raw.startswith("```"):
            raw = raw.strip()
            raw = raw.strip("`").strip()
            raw = raw.replace("json\n", "", 1).strip()

        data = json.loads(raw)

        ok, errors = validate_course_json(data)
        if not ok:
            raise ValueError("AI output failed validation:\n- " + "\n- ".join(errors))

        return data
