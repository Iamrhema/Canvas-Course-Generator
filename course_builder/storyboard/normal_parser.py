import re
from typing import Optional, List, Tuple
from course_builder.models import Course, CourseMeta, Module, Item
from course_builder.utils import slugify, text_to_html

class NormalStoryboardParser:
    """
    Parses the user's normal storyboard format into the canonical Course model.
    """

    def parse(self, text: str) -> Course:
        blocks = [b.strip() for b in text.split("---") if b.strip()]
        meta = self._parse_header(text)
        course = Course(meta=meta, modules=[])

        current_module: Optional[Module] = None

        for block in blocks:
            lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
            if not lines:
                continue

            # MODULE
            if lines[0].upper().startswith("MODULE:"):
                title = self._parse_module_title(lines[0])
                current_module = Module(module_id=slugify(title), name=title, published=True)
                course.modules.append(current_module)
                continue

            if current_module is None:
                current_module = Module(module_id="start-here", name="Start Here", published=True)
                course.modules.append(current_module)

            # PAGE
            if lines[0].upper().startswith("PAGE:"):
                title = lines[0].split(":", 1)[1].strip()
                content = self._read_section(lines, "CONTENT")
                html = f"<h1>{title}</h1>\n{text_to_html(content)}"
                current_module.items.append(Item(type="page", title=title, html=html))
                continue

            # ASSIGNMENT
            if lines[0].upper().startswith("ASSIGNMENT:"):
                title = lines[0].split(":", 1)[1].strip()
                instr = self._read_section(lines, "INSTRUCTIONS")
                points = self._read_number(lines, "POINTS")
                due_days = self._read_int(lines, "DUE_DAYS")

                html = f"<h1>{title}</h1>\n{text_to_html(instr)}"
                current_module.items.append(Item(
                    type="assignment",
                    title=title,
                    html=html,
                    points=points,
                    due_in_days=due_days,
                    submission_types=["online_text_entry"],
                ))
                continue

        course.ensure_start_here()
        return course

    def _parse_header(self, text: str) -> CourseMeta:
        header_lines = text.strip().splitlines()[:40]
        data = {}
        for line in header_lines:
            m = re.match(r"^(COURSE|CODE|INSTRUCTOR|DESCRIPTION)\s*:\s*(.*)$", line.strip(), re.I)
            if m:
                data[m.group(1).upper()] = m.group(2).strip()
        return CourseMeta(
            title=data.get("COURSE", "Untitled Course"),
            code=data.get("CODE"),
            instructor=data.get("INSTRUCTOR"),
            description=data.get("DESCRIPTION"),
        )

    def _parse_module_title(self, line: str) -> str:
        raw = line.split(":", 1)[1].strip()
        # "0 | Start Here" -> "Start Here"
        if "|" in raw:
            raw = raw.split("|", 1)[1].strip()
        return raw

    def _read_section(self, lines: List[str], key: str) -> str:
        """Reads multi-line section after KEY: until next KEY-like line or end."""
        key_upper = key.upper() + ":"
        for i, ln in enumerate(lines):
            if ln.upper().startswith(key_upper):
                return "\n".join(lines[i+1:]).strip()
        return ""

    def _read_number(self, lines: List[str], key: str) -> Optional[float]:
        key_upper = key.upper() + ":"
        for ln in lines:
            if ln.upper().startswith(key_upper):
                val = ln.split(":", 1)[1].strip()
                if re.match(r"^\d+(\.\d+)?$", val):
                    return float(val)
        return None

    def _read_int(self, lines: List[str], key: str) -> Optional[int]:
        key_upper = key.upper() + ":"
        for ln in lines:
            if ln.upper().startswith(key_upper):
                val = ln.split(":", 1)[1].strip()
                if val.isdigit():
                    return int(val)
        return None
