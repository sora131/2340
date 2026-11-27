import streamlit as st
import canvas_monitor as cm
import time
import json
from pdf_input import extract_lecture_pdf
from datetime import datetime, timezone

st.set_page_config(page_title="Canvas LMS & Pre-Learn Hub", page_icon="🏫", layout="wide")

if "canvas_notes_db" not in st.session_state:
    st.session_state["canvas_notes_db"] = [
        {
            "id": 1,
            "course": "Discrete Mathematics (MA2185)",
            "title": "Lecture 1: Introduction to Logic & Propositions",
            "content": "Propositional logic deals with propositions that can be true or false. Basic logical operators include AND, OR, NOT, and Implication. Truth tables are used to evaluate logical statements.",
            "timestamp": "2026-10-26 10:00",
            "study_guide": [
                "Propositional logic studies statements that are either True or False.",
                "Key operators: AND (conjunction), OR (disjunction), NOT (negation), and Implication (if-then).",
                "Truth tables are mathematical tables used to determine if a compound statement is true."
            ],
            "quiz": [
                {
                    "question": "Which of the following logical operators represents 'if-then'?",
                    "options": {"A": "AND (Conjunction)", "B": "OR (Disjunction)", "C": "Implication", "D": "Negation"},
                    "answer": "C",
                    "explanation": "Implication (represented by an arrow) is the 'if p, then q' statement."
                }
            ]
        }
    ]

if "selected_note_id" not in st.session_state:
    st.session_state["selected_note_id"] = st.session_state["canvas_notes_db"][0]["id"]

st.session_state.setdefault("evaluation_runs", [])

st.sidebar.title("⚙️ System Settings")

api_key = st.sidebar.text_input(
    "OpenRouter API Key", 
    type="password", 
    help="Required for AI generation. Get a key from openrouter.ai",
    key="global_openrouter_api_key_field"
)

model = st.sidebar.text_input("Model ID", value="openrouter/free")
st.sidebar.caption("Use the same model ID for all comparisons. The free router can select different models.")
st.caption("Research prototype: PDF or text input, external LLM, simulated LMS. No Canvas API or RAG. The initial Logic module is a pre-written example, not a test result.")

discord_webhook = st.sidebar.text_input(
    "Discord Webhook URL (Optional)", 
    placeholder="https://discord.com/api/webhooks/...",
    key="global_discord_webhook_field"
)

st.sidebar.markdown("---")
st.sidebar.info(
    "💡 **Demo Guide:**\n\n"
    "1. Enter your OpenRouter Key in the sidebar.\n"
    "2. Go to **Professor Portal** to upload a lecture PDF and publish it.\n"
    "3. Switch to **Student Portal** to instantly see the AI-generated pre-reading guide and play the Duolingo quiz!"
)

tab_admin, tab_student = st.tabs([
    "👨‍🏫 Professor Portal (Canvas LMS)", 
    "🎓 Student Portal (Pre-Learn & Quiz)"
])

with tab_admin:
    st.header("🏫 Canvas Course Management")
    st.subheader("Upload & Publish New Lecture Module")
    st.caption("You are currently acting as **Instructor / Course Admin**.")

    with st.form("publish_note_form"):
        admin_course = st.selectbox(
            "Select Course", 
            ["AI: Past, Present and Future (GE2340)", "Discrete Mathematics (MA2185)", "Operating Systems (CS3001)", "Linear Algebra (MA1101)"],
            key="admin_course_selectbox"
        )
        admin_title = st.text_input(
            "Module / Lecture Title", 
            value="Lecture 5: Matrix Multiplication & Applications", 
            key="admin_lecture_title_field"
        )
        input_mode = st.radio("Lecture source", ["Upload PDF", "Paste text"])
        uploaded_pdf = st.file_uploader("Lecture slides (PDF)", type=["pdf"])
        st.caption("PDF is used in Upload PDF mode only. Selectable text is extracted locally; on generation it is sent to the external AI provider. Images, diagrams and some equations may not be captured. No OCR.")
        pasted_content = st.text_area("Lecture Notes Content (used in Paste text mode)", height=180)
        submit_btn = st.form_submit_button("📤 Publish Lecture Note & Generate Study Path")

    if submit_btn:
        admin_content = pasted_content
        source_info = {"input_mode": input_mode}
        source_error = None
        if input_mode == "Upload PDF":
            if uploaded_pdf is None:
                source_error = "Please upload a lecture PDF."
            else:
                try:
                    admin_content, pdf_info = extract_lecture_pdf(uploaded_pdf.getvalue())
                    source_info.update(pdf_info)
                    source_info["filename"] = uploaded_pdf.name
                    st.info(f"Read {pdf_info['pdf_pages']} PDF pages ({len(admin_content):,} characters).")
                    if pdf_info["pages_without_text"]:
                        st.warning(f"Pages without extractable text: {pdf_info['pages_without_text']}. Their visual content is not included.")
                    with st.expander("Preview extracted lecture text"):
                        st.text(admin_content)
                except ValueError as exc:
                    source_error = str(exc)
        if source_error:
            st.error(source_error)
        elif not api_key:
            st.error("⚠️ Please provide your OpenRouter API Key in the sidebar before publishing!")
        elif not admin_content.strip():
            st.warning("⚠️ Lecture content cannot be empty!")
        else:
            with st.status("Processing lecture material...", expanded=True) as status:
                st.write("1. Reading lecture text...")
                time.sleep(0.5)

                st.write("2. 🤖 AI Pipeline: Analyzing text & generating Duolingo study path via OpenRouter...")
                ai_result = cm.generate_study_guide_and_quiz(admin_content, user_api_key=api_key, model=model)
                st.session_state["evaluation_runs"].append({"title": admin_title, "course": admin_course, "source_text": admin_content, "source_info": source_info, "result": ai_result})
                
                if "error" in ai_result:
                    status.update(label="❌ AI Pipeline Failed!", state="error")
                    st.error(ai_result["error"])
                else:
                    st.write("3. 📲 Webhook: Dispatching instant student alert notification...")
                    if discord_webhook:
                        notification_ok = cm.send_push_notification(admin_course, admin_title, discord_webhook)
                        if not notification_ok:
                            st.warning("Generation succeeded, but the notification failed.")
                    time.sleep(0.3)
                    
                    new_id = len(st.session_state["canvas_notes_db"]) + 1
                    new_entry = {
                        "id": new_id,
                        "course": admin_course,
                        "title": admin_title,
                        "content": admin_content,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "metadata": ai_result.get("metadata", {}),
                        "source_info": source_info,
                        "study_guide": ai_result.get("study_guide", []),
                        "quiz": ai_result.get("quiz", [])
                    }
                    
                    st.session_state["canvas_notes_db"].insert(0, new_entry)
                    
                    st.session_state["selected_note_id"] = new_id
                    if "student_selectbox_index" in st.session_state:
                        st.session_state["student_selectbox_index"] = 0
                    
                    status.update(label="✅ Note successfully published and study path synthesized!", state="complete")
                    st.success("🎉 Note is now LIVE! Switch to the **Student Portal** tab to play.")

    st.markdown("---")
    st.subheader("📚 Published Modules (simulated LMS)")
    for note in st.session_state["canvas_notes_db"]:
        st.write(f"📁 **[{note['course']}]** {note['title']} *(Published: {note['timestamp']})*")

with tab_student:
    st.header("🦉 Pre-Learn & Duolingo Post-Test Path")
    st.caption("Student view (demo; no authentication). Pre-learn key concepts before lecture.")

    notes_db = st.session_state["canvas_notes_db"]

    if not notes_db:
        st.info("No lecture notes published yet. Please ask the instructor to upload notes from the Professor Portal first.")
    else:
        id_list = [n["id"] for n in notes_db]
        note_titles = [f"[{n['course']}] {n['title']}" for n in notes_db]
        
        current_id = st.session_state.get("selected_note_id", id_list[0])
        if current_id not in id_list:
            current_id = id_list[0]
            st.session_state["selected_note_id"] = current_id
            
        default_index = id_list.index(current_id)

        def on_selectbox_change():
            selected_idx = st.session_state["student_selectbox_index"]
            st.session_state["selected_note_id"] = id_list[selected_idx]

        st.selectbox(
            "Select Lecture Module to Pre-learn:", 
            range(len(note_titles)), 
            index=default_index,
            format_func=lambda i: note_titles[i],
            key="student_selectbox_index",
            on_change=on_selectbox_change
        )
        
        selected_note = next(n for n in notes_db if n["id"] == st.session_state["selected_note_id"])

        col1, col2 = st.columns([1, 1])

        with col1:
            st.markdown("### 📄 Original Canvas Lecture Note")
            st.info(f"**Course:** {selected_note['course']}\n\n**Published:** {selected_note['timestamp']}")
            st.text_area(
                "Full Note Content", 
                selected_note["content"], 
                height=250, 
                disabled=True, 
                key=f"full_note_content_view_{selected_note['id']}"
            )

        with col2:
            st.markdown("### ⚡ AI Study Guide (Pre-reading Summary)")
            if selected_note["study_guide"]:
                for bullet in selected_note["study_guide"]:
                    st.markdown(f"✔ **{bullet}**")
            else:
                st.write("*(No AI study guide generated for this module)*")

        st.markdown("---")
        st.markdown("### 🎮 Interactive Duolingo Post-Test")

        if selected_note["quiz"]:
            score = 0
            total_questions = len(selected_note["quiz"])
            
            questions_answered = 0
            
            for q_idx, q in enumerate(selected_note["quiz"]):
                st.markdown(f"**Q{q_idx + 1}: {q['question']}**")
                
                placeholder_option = "Select an option..."
                opts = [placeholder_option] + [f"{k}: {v}" for k, v in q["options"].items()]
                
                radio_key = f"user_choice_{selected_note['id']}_{q_idx}"
                
                user_choice = st.radio(
                    f"Choose answer for Q{q_idx + 1}:", 
                    opts, 
                    index=0, 
                    key=radio_key,
                    label_visibility="collapsed" 
                )

                if user_choice != placeholder_option:
                    questions_answered += 1
                    chosen_letter = user_choice.split(":")[0]
                    if chosen_letter == q["answer"]:
                        st.success("🎯 Correct! +10 XP")
                        score += 1
                    else:
                        st.error("❌ Keep learning! Try reviewing the slides above.")
                        st.info(f"💡 Explanation: {q.get('explanation', 'Review the lecture note carefully.')}")
                else:
                    st.write("⏳ *Please select your answer above to get feedback.*")

            st.metric(label="Module Mastery Score", value=f"{score}/{total_questions} Correct")
            
            if questions_answered == total_questions and score == total_questions:
                st.balloons()
        else:
            st.write("*(No quiz available for this module)*")


st.markdown("---")
st.subheader("Evaluation evidence")
st.caption("Download after testing. Includes source text, generated answers, failures, model and elapsed time. No API key or webhook is exported. Save before closing the session.")
if st.session_state["evaluation_runs"]:
    st.download_button("Download all test runs (JSON)",
        data=json.dumps(st.session_state["evaluation_runs"], ensure_ascii=False, indent=2),
        file_name="evaluation_runs.json", mime="application/json")
    st.write(f"Recorded attempts: {len(st.session_state['evaluation_runs'])}")
