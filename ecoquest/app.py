import streamlit as st
from utils.session import load_knowledge_base, get_all_submodules, get_progress_summary
from utils.llm import generate_question, evaluate_answer

# ── Page config ──────────────────────────────────────────────
st.set_page_config(page_title="EcoQuest 🌱", page_icon="🌱")

KB_PATH = "knowledge_base/solar_knowledge_base.json"

# ── Initialise session state ──────────────────────────────────
if "kb" not in st.session_state:
    st.session_state.kb = load_knowledge_base(KB_PATH)

if "submodules" not in st.session_state:
    st.session_state.submodules = get_all_submodules(st.session_state.kb)

if "index" not in st.session_state:
    st.session_state.index = 0          # which submodule we're on

if "score" not in st.session_state:
    st.session_state.score = 0

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # list of {role, content} dicts

if "current_question" not in st.session_state:
    st.session_state.current_question = None

if "awaiting_answer" not in st.session_state:
    st.session_state.awaiting_answer = False  # True = user needs to answer

if "started" not in st.session_state:
    st.session_state.started = False


# ── Helper — add a message to history and display it ─────────
def add_message(role: str, content: str):
    st.session_state.chat_history.append({"role": role, "content": content})


def format_question(q: dict) -> str:
    """Formats a question dict into a readable string for display."""
    text = f"**Question:** {q['question']}"
    if q["type"] == "multiple_choice" and "options" in q:
        text += "\n\n" + "\n".join(q["options"])
    elif q["type"] == "true_false":
        text += "\n\n*(Answer True or False)*"
    elif q["type"] == "fill_in_blank":
        text += "\n\n*(Fill in the blank)*"
    elif q["type"] == "one_word":
        text += "\n\n*(One word answer)*"
    return text


# ── Sidebar ───────────────────────────────────────────────────
with st.sidebar:
    st.title("EcoQuest 🌱")
    st.markdown("**Topic:** Solar Energy ☀️")
    total = len(st.session_state.submodules)
    idx = st.session_state.index
    if idx > 0:
        st.markdown(get_progress_summary(idx, total))
        st.progress(idx / total)
        st.metric("Score", f"{st.session_state.score} / {idx}")
    if st.button("🔄 Restart"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()


# ── Main chat area ────────────────────────────────────────────
st.title("EcoQuest 🌱")

# Display all past messages
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ── Welcome screen ────────────────────────────────────────────
if not st.session_state.started:
    with st.chat_message("assistant"):
        st.markdown(
            "Hey there! I'm **EcoQuest** 🌱\n\n"
            "I'll teach you about **Solar Energy** through short lessons and quick questions.\n\n"
            "Ready to start? Press the button below!"
        )
    if st.button("☀️ Start Learning"):
        st.session_state.started = True
        st.rerun()
    st.stop()

# ── Main learning loop ────────────────────────────────────────
submodules = st.session_state.submodules
index = st.session_state.index

# Check if course is complete
if index >= len(submodules):
    with st.chat_message("assistant"):
        st.markdown(
            f"🏆 **Congratulations! You've completed the Solar Energy module!**\n\n"
            f"Final score: **{st.session_state.score} out of {len(submodules)}**\n\n"
            f"You now understand how solar energy works, its history, technology, benefits, "
            f"challenges, and future. Well done! 🌍"
        )
    st.stop()

current_sub = submodules[index]

# ── Deliver lesson if not yet done ───────────────────────────
if not st.session_state.awaiting_answer and st.session_state.current_question is None:
    lesson_msg = (
        f"**{current_sub['module_title']} — {current_sub['title']}**\n\n"
        f"{current_sub['content']}\n\n"
        f"---\n*Take a moment to read that, then I'll ask you a question!*"
    )
    add_message("assistant", lesson_msg)

    # Generate question silently in background
    with st.spinner("Preparing your question..."):
        q = generate_question(current_sub["content"])
    st.session_state.current_question = q
    st.session_state.awaiting_answer = True

    add_message("assistant", format_question(q))
    st.rerun()

# ── Await user answer ─────────────────────────────────────────
if st.session_state.awaiting_answer:
    user_input = st.chat_input("Your answer...")

    if user_input:
        add_message("user", user_input)

        q = st.session_state.current_question
        with st.spinner("Checking your answer..."):
            result = evaluate_answer(
                question=q["question"],
                correct_answer=q["correct_answer"],
                user_answer=user_input
            )

        if result["is_correct"]:
            st.session_state.score += 1

        add_message("assistant", result["feedback"])

        # Move to next submodule
        st.session_state.index += 1
        st.session_state.current_question = None
        st.session_state.awaiting_answer = False
        st.rerun()