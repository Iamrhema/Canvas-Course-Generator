import json
import streamlit as st
from canvasapi import Canvas

from course_builder.storyboard.normal_parser import NormalStoryboardParser
from course_builder.storyboard.dsl_normalizer import CanvasDSLNormalizer
from course_builder.storyboard.dsl_parser import CanvasDSLParser
from course_builder.planning.action_plan import ActionPlanBuilder
from course_builder.canvas.publisher import CanvasPublisher
from course_builder.canvas.exceptions import CanvasPublishError

from course_builder.ai.groq_client import GroqAIClient
from course_builder.ai.normalizer import AINormalizer
from course_builder.ai.to_models import course_json_to_models


st.set_page_config(page_title="Storyboard → Canvas Builder (Groq AI + Quizzes)", layout="wide")
st.title("Storyboard → Canvas Builder (Groq AI + Quizzes)")
st.caption("Upload storyboard → AI normalize → DSL → Plan → Publish (Modules/Pages/Assignments/Classic Quizzes)")

# services
normal_parser = NormalStoryboardParser()
dsl_norm = CanvasDSLNormalizer()
dsl_parser = CanvasDSLParser()
planner = ActionPlanBuilder()

# state
st.session_state.setdefault("storyboard_text", "")
st.session_state.setdefault("course_json", None)
st.session_state.setdefault("dsl", "")
st.session_state.setdefault("actions", [])

left, right = st.columns([1, 1])

with left:
    st.subheader("1) Upload storyboard (.txt)")
    uploaded = st.file_uploader("Upload storyboard file", type=["txt"], key="uploader_storyboard")
    if uploaded is not None:
        st.session_state.storyboard_text = uploaded.read().decode("utf-8", errors="replace")
        st.success("Storyboard loaded.")
        with st.expander("Preview storyboard"):
            st.text(st.session_state.storyboard_text)

    st.subheader("2) AI normalization (Groq)")
    use_ai = st.checkbox("Use AI to normalize storyboard", value=True, key="use_ai")
    groq_model = st.text_input("Groq model", value="llama-3.1-8b-instant", key="groq_model")

    # Secrets status (does not reveal key)
    if "GROQ_API_KEY" in st.secrets:
        st.success("Groq API key loaded from Streamlit secrets ✅")
    else:
        st.error("Groq API key missing ❌ Add GROQ_API_KEY to .streamlit/secrets.toml")

    st.subheader("3) Canvas connection")
    api_url = st.text_input("Canvas Base URL", value="https://canvas.instructure.com", key="api_url")
    token = st.text_input("Canvas API Token", type="password", key="canvas_token")
    course_id_str = st.text_input("Course ID (number)", value="", key="course_id")
    tz_hours = st.number_input("Timezone offset hours (SA +2)", value=2, step=1, key="tz_hours")

    st.subheader("4) Actions")
    build_btn = st.button("🧱 Build DSL + Plan", type="primary",
                          disabled=not st.session_state.storyboard_text.strip(), key="btn_build")
    test_btn = st.button("✅ Test Connection",
                         disabled=not (api_url.strip() and token.strip() and course_id_str.strip().isdigit()),
                         key="btn_test")
    dry_run = st.checkbox("Dry run (don't publish)", value=True, key="dry_run")
    publish_btn = st.button(
        "🚀 Publish to Canvas",
        disabled=(dry_run or not (api_url.strip() and token.strip() and course_id_str.strip().isdigit()
                                  and st.session_state.actions)),
        key="btn_publish"
    )

with right:
    st.subheader("Output")
    status_box = st.empty()
    json_box = st.empty()
    dsl_box = st.empty()
    plan_box = st.empty()
    logs_box = st.empty()


def validate_connection_inputs() -> bool:
    if not api_url.strip():
        status_box.error("Canvas Base URL is required.")
        return False
    if not token.strip():
        status_box.error("Canvas API Token is required.")
        return False
    if not course_id_str.strip().isdigit():
        status_box.error("Course ID must be numeric.")
        return False
    return True


if build_btn:
    try:
        if use_ai:
            # Reads API key from st.secrets (backend only)
            groq = GroqAIClient(model=groq_model.strip() or "llama-3.1-8b-instant")
            ai_norm = AINormalizer(groq)

            course_json = ai_norm.normalize(st.session_state.storyboard_text)
            st.session_state.course_json = course_json
            course = course_json_to_models(course_json)
        else:
            st.session_state.course_json = None
            course = normal_parser.parse(st.session_state.storyboard_text)

        # DSL + Plan
        dsl = dsl_norm.to_dsl(course)
        _, blocks = dsl_parser.parse(dsl)
        actions = planner.build(blocks)

        st.session_state.dsl = dsl
        st.session_state.actions = actions

        status_box.success(f"Built ✅ Blocks: {len(blocks)} | Actions: {len(actions)}")

    except Exception as e:
        status_box.error(f"Build failed ❌ {e}")


# Render previews
if st.session_state.course_json is not None:
    json_box.code(json.dumps(st.session_state.course_json, indent=2), language="json")

if st.session_state.dsl:
    dsl_box.text_area("API-friendly DSL (generated)", value=st.session_state.dsl, height=260, key="dsl_preview")

if st.session_state.actions:
    plan_box.code(json.dumps([{"type": a.type, "payload": a.payload} for a in st.session_state.actions], indent=2),
                  language="json")


if test_btn:
    if validate_connection_inputs():
        try:
            canvas = Canvas(api_url.strip(), token.strip())
            c = canvas.get_course(int(course_id_str.strip()))
            status_box.success(f"Connection OK ✅ Course: {c.name}")
        except Exception as e:
            status_box.error(f"Connection failed ❌ {e}")


if publish_btn:
    if validate_connection_inputs():
        try:
            publisher = CanvasPublisher(
                api_url=api_url.strip(),
                token=token.strip(),
                course_id=int(course_id_str.strip()),
                tz_hours=int(tz_hours),
            )
            result = publisher.publish(st.session_state.actions)
            status_box.success("Publish complete ✅")
            logs_box.code(json.dumps(result.logs, indent=2), language="json")
        except CanvasPublishError as e:
            status_box.error(f"Publish error ❌ {e}")
        except Exception as e:
            status_box.error(f"Unexpected publish failure ❌ {e}")
