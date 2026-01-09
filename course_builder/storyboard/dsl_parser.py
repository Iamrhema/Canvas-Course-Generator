import json
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

@dataclass
class Block:
    kind: str
    payload: Dict[str, Any]

class CanvasDSLParser:
    """
    Parses the DSL produced by CanvasDSLNormalizer.
    Blocks are separated by lines containing '---'
    """

    def parse(self, dsl_text: str) -> Tuple[Dict[str, Any], List[Block]]:
        parts = [p.strip() for p in dsl_text.split("---") if p.strip()]
        blocks: List[Block] = []
        meta: Dict[str, Any] = {}

        # meta lines are at top until first MODULE:
        header_lines: List[str] = []
        for line in dsl_text.splitlines():
            if line.strip() == "MODULE:":
                break
            header_lines.append(line)

        for ln in header_lines:
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()

        for part in parts:
            lines = [ln.rstrip("\n") for ln in part.splitlines() if ln.strip()]
            if not lines:
                continue

            kind = lines[0].strip().rstrip(":").upper()
            payload = self._parse_kv_block(lines[1:])

            blocks.append(Block(kind=kind, payload=payload))

        return meta, blocks

    def _parse_kv_block(self, lines: List[str]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ":" not in ln:
                i += 1
                continue

            key, rest = ln.split(":", 1)
            key = key.strip()
            rest = rest.strip()

            if rest == "|":
                # collect indented block
                i += 1
                buf: List[str] = []
                while i < len(lines) and (lines[i].startswith("    ") or lines[i].startswith("\t")):
                    buf.append(lines[i].lstrip().rstrip("\n"))
                    i += 1
                out[key] = "\n".join(buf).strip()
                continue

            # parse json arrays for known fields
            if key in ("submission_types",):
                try:
                    out[key] = json.loads(rest)
                except Exception:
                    out[key] = rest
            else:
                out[key] = rest

            i += 1

        # convert booleans if present
        for bkey in ("published", "publish"):
            if bkey in out:
                out[bkey] = str(out[bkey]).lower() == "true"

        # numeric conversions
        if "points" in out and out["points"] != "":
            try:
                out["points"] = float(out["points"])
            except Exception:
                pass
        if "due_in_days" in out and out["due_in_days"] != "":
            try:
                out["due_in_days"] = int(out["due_in_days"])
            except Exception:
                pass

        # parse questions_json if present
        if "questions_json" in out and out["questions_json"]:
            try:
                out["questions_json"] = json.loads(out["questions_json"])
            except Exception:
                # leave as string if broken; publisher will fail validation
                pass

        return out
