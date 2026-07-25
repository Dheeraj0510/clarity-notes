"""ClarityNotes — Streamlit UI for turning transcripts into structured notes."""

import streamlit as st

from database import get_all_sessions, get_session, init_db, save_session
from extractor import ExtractionError, extract_notes
from models import Session

# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ClarityNotes",
    page_icon="📝",
    layout="wide",
)

# Create the database on first run
init_db()

# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------
if "transcript" not in st.session_state:
    st.session_state.transcript = ""

if "current_result" not in st.session_state:
    st.session_state.current_result = None

if "selected_session_id" not in st.session_state:
    st.session_state.selected_session_id = None


def load_session_into_view(session: Session) -> None:
    """Populate the main view from a saved session."""
    st.session_state.transcript = session.raw_transcript
    st.session_state.current_result = {
        "summary": session.summary,
        "simplified_summary": session.simplified_summary,
        "action_items": session.action_items,
    }
    st.session_state.selected_session_id = session.id


def display_results(result: dict) -> None:
    """Render the three output sections."""
    st.subheader("Summary")
    st.write(result["summary"])

    st.subheader("Simplified Summary")
    st.info(result["simplified_summary"])

    st.subheader("Action Items")
    action_items = result.get("action_items", [])
    if not action_items:
        st.write("No action items found.")
    else:
        for i, item in enumerate(action_items):
            task = item.get("task", "Untitled task")
            owner = item.get("owner")
            due_date = item.get("due_date")

            details = []
            if owner:
                details.append(f"Owner: {owner}")
            if due_date:
                details.append(f"Due: {due_date}")

            label = task
            if details:
                label = f"{task}  ({', '.join(details)})"

            st.checkbox(label, key=f"action_{st.session_state.selected_session_id}_{i}")


# ---------------------------------------------------------------------------
# Sidebar — session history
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("History")
    sessions = get_all_sessions()

    if not sessions:
        st.caption("No saved sessions yet.")
    else:
        for session in sessions:
            # Short preview label: date + first 40 chars of summary
            created = session.created_at.strftime("%Y-%m-%d %H:%M")
            preview = session.summary[:40] + ("…" if len(session.summary) > 40 else "")
            label = f"#{session.id} · {created}\n{preview}"

            if st.button(label, key=f"session_{session.id}", use_container_width=True):
                load_session_into_view(session)
                st.rerun()

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
st.title("ClarityNotes")
st.caption("Paste a lecture or meeting transcript and get a structured, accessible summary.")

# File upload can replace the text area content
uploaded = st.file_uploader("Upload a .txt transcript (optional)", type=["txt"])

if uploaded is not None:
    st.session_state.transcript = uploaded.read().decode("utf-8")

transcript = st.text_area(
    "Transcript",
    value=st.session_state.transcript,
    height=250,
    placeholder="Paste your transcript here…",
)

# Keep session state in sync when the user edits the text area
st.session_state.transcript = transcript

col1, _ = st.columns([1, 4])
with col1:
    generate_clicked = st.button("Generate Notes", type="primary", use_container_width=True)

if generate_clicked:
    try:
        with st.spinner("Generating notes…"):
            result = extract_notes(transcript)

        # Save to database automatically
        session_id = save_session(
            {
                "raw_transcript": transcript,
                "summary": result["summary"],
                "simplified_summary": result["simplified_summary"],
                "action_items": result["action_items"],
            }
        )

        st.session_state.current_result = result
        st.session_state.selected_session_id = session_id
        st.success(f"Notes saved as session #{session_id}.")

    except ExtractionError as exc:
        st.error(str(exc))

# Show results for the current or loaded session
if st.session_state.current_result:
    st.divider()
    display_results(st.session_state.current_result)
