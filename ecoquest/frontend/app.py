import streamlit as st
import requests
import os
import random

API_URL = os.getenv("API_URL", "http://backend:8000")

st.set_page_config(page_title="EcoQuest 🌱", page_icon="🌱", layout="centered")

def fetch_api(endpoint, method="GET", json_data=None):
    url = f"{API_URL}{endpoint}"
    try:
        if method == "GET":
            res = requests.get(url)
        else:
            res = requests.post(url, json=json_data)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        st.error(f"Cannot connect to backend: {e}")
        st.stop()

def get_playful_transition():
    transitions = [
        "Let's keep the momentum going! 🚀 Here is your next one:",
        "Ready for another challenge? 👀 Let's see how you do with this:",
        "Now let’s change gears a bit. 🔥 What do you think about this:",
        "Let's see if you can nail this one! 🧠",
        "Moving forward! ⚡ Let's see:"
    ]
    return random.choice(transitions)

def get_fact_intro():
    intros = [
        "💡 **Did you know?**",
        "🧠 **Fun fact:**",
        "🌍 **Here is an interesting detail:**",
        "⚡ **Quick insight:**",
        "🔍 **Something to think about:**"
    ]
    return random.choice(intros)

# --- Session State Initialization ---
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant", 
            "content": (
                "Hey there! I’m EcoQuest 🌱\n\n"
                "I make learning about renewable energy fun through interactive questions, mini challenges, and quick games.\n\n"
                "So, what renewable energy source would you like to explore today?\n\n"
                "☀️ **Solar Energy**\n🌬️ **Wind Energy**\n💧 **Hydropower**\n🌋 **Geothermal Energy**"
            )
        }
    ]
if "chosen_topic" not in st.session_state:
    st.session_state.chosen_topic = None
if "current_q" not in st.session_state:
    st.session_state.current_q = None
if "current_module" not in st.session_state:
    st.session_state.current_module = 0
if "awaiting_reset_choice" not in st.session_state:
    st.session_state.awaiting_reset_choice = False

# --- UI Rendering ---
st.title("🌱 EcoQuest Chat")
st.markdown("---")

# Render historical timeline of chat
for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# MINIMALIST PROGRESS TRACKER
if st.session_state.chosen_topic and not st.session_state.awaiting_reset_choice:
    current_state = fetch_api(f"/api/state/{st.session_state.chosen_topic}")
    if current_state:
        m_idx = current_state.get("current_module_index", 0)
        l_idx = current_state.get("current_lesson_index", 0)
        st.session_state.current_module = m_idx  
        st.markdown(
            f"""
            <div style="text-align: center; color: #64748B; font-size: 0.85rem; margin: 20px 0 10px 0; border-top: 1px dashed #334155; padding-top: 8px;">
                🌍 <b>{st.session_state.chosen_topic.upper()} TRACK</b> &nbsp;|&nbsp; 📖 Module {m_idx + 1} &nbsp;|&nbsp; 📝 Lesson {l_idx + 1}
            </div>
            """, 
            unsafe_allow_html=True
        )

user_message = st.chat_input("Send a message to EcoQuest...")

if user_message:
    user_message_clean = user_message.strip().lower()
    st.session_state.chat_history.append({"role": "user", "content": user_message})
    
    # SYSTEM COMMAND: Global Hard Reset Bypass
    if user_message_clean == "reset" and st.session_state.chosen_topic:
        fetch_api("/api/state/reset", "POST", {"topic": st.session_state.chosen_topic, "mode": "total"})
        st.session_state.chat_history.append({"role": "assistant", "content": f"Progress for {st.session_state.chosen_topic.capitalize()} reset! Let's start fresh."})
        st.session_state.current_q = None
        st.rerun()

    # SYSTEM COMMAND: Retry connection (Preserves strict failure checks)
    if user_message_clean == "retry" and st.session_state.chosen_topic:
        with st.spinner("🔄 Retrying connection..."):
            q_data = fetch_api("/api/generate-question", "POST", {"topic": st.session_state.chosen_topic})
            st.session_state.current_q = q_data
            
            q_text = f"{q_data.get('question')}"
            if q_data.get("type") == "multiple_choice":
                q_text += "\n\n" + "  \n".join(q_data.get("options", []))
            elif q_data.get("type") == "true_false":
                q_text += "\n\n*(True or False?)*"
            
            if "taking a quick nap" in q_text or q_data.get("type") == "error":
                q_text += "\n\n*(Type **retry** to attempt generating this question again!)*"
            
            st.session_state.chat_history.append({"role": "assistant", "content": f"Let's try that again!\n\n{q_text}"})
            st.rerun()

    # SYSTEM ROUTING: Process Dynamic Reset Confirmation Mode Options
    if st.session_state.awaiting_reset_choice and st.session_state.chosen_topic:
        topic = st.session_state.chosen_topic
        if "1" in user_message_clean or "current" in user_message_clean:
            res = fetch_api("/api/state/reset", "POST", {"topic": topic, "mode": "module"})
            st.session_state.awaiting_reset_choice = False
        elif "2" in user_message_clean or "all over" in user_message_clean or "entire" in user_message_clean or "scratch" in user_message_clean:
            res = fetch_api("/api/state/reset", "POST", {"topic": topic, "mode": "total"})
            st.session_state.awaiting_reset_choice = False
        else:
            st.session_state.chat_history.append({
                "role": "assistant", 
                "content": "Please select a valid option:\nType **1** to restart your current module.\nType **2** to start the entire course from the beginning."
            })
            st.rerun()
            
        q_data = fetch_api("/api/generate-question", "POST", {"topic": topic})
        st.session_state.current_q = q_data
        
        q_text = f"{q_data.get('question')}"
        if q_data.get("type") == "multiple_choice":
            q_text += "\n\n" + "  \n".join(q_data.get("options", []))
        elif q_data.get("type") == "true_false":
            q_text += "\n\n*(True or False?)*"
            
        st.session_state.chat_history.append({
            "role": "assistant", 
            "content": f"🔄 {res.get('message')}\n\nHere is your challenge:\n\n{q_text}"
        })
        st.rerun()

    with st.spinner("🤖 Thinking..."):
        # 1. Check user intent via the backend API
        intent = fetch_api("/api/intent", "POST", {"user_text": user_message})
        new_topic = intent.get("new_topic")

        # Properly catch and output the exact custom failure string from intent.py
        if intent.get("reply") and "api isnt working" in intent["reply"]:
            failure_msg = intent["reply"] + "\n\n*(Type **retry** to check the connection again!)*"
            st.session_state.chat_history.append({"role": "assistant", "content": failure_msg})
            st.rerun()

        # 2. Intercept Reset / Learn From Scratch Intent
        elif intent.get("is_reset_intent") and st.session_state.chosen_topic:
            st.session_state.awaiting_reset_choice = True
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": (
                    "I can absolutely help you start fresh! How would you like to handle this? 🤔\n\n"
                    "👉 **Option 1**: Take me back to **Lesson 1 of my current module**.\n"
                    "👉 **Option 2**: Start the **entire course all over again** (Module 1, Lesson 1).\n\n"
                    "*Reply with **1** or **2** to choose your path!*"
                )
            })
            st.rerun()

        # 3. Handle True Topic Selection/Switch
        elif intent.get("is_topic_selection") and new_topic:
            st.session_state.chosen_topic = new_topic
            
            state = fetch_api(f"/api/state/{new_topic}")
            course = fetch_api(f"/api/course/{new_topic}")
            mod_idx = state.get("current_module_index", 0)
            
            modules = course.get("modules", [])
            mod_title = modules[mod_idx].get("title", f"Module {mod_idx + 1}") if modules else "Introduction"

            q_data = fetch_api("/api/generate-question", "POST", {"topic": new_topic})
            st.session_state.current_q = q_data

            q_text = f"{q_data.get('question')}"
            if q_data.get("type") == "multiple_choice":
                q_text += "\n\n" + "  \n".join(q_data.get("options", []))
            elif q_data.get("type") == "true_false":
                q_text += "\n\n*(True or False?)*"
                
            if "taking a quick nap" in q_text or q_data.get("type") == "error":
                q_text += "\n\n*(Type **retry** to attempt generating this question again!)*"

            reply_text = intent.get("reply", f"Great choice! Let's dive into {new_topic.capitalize()}.")
            full_welcome = f"{reply_text}\n\nLet's start with **Module {mod_idx + 1}: {mod_title}**.\n\nHere is your first challenge:\n\n{q_text}"
            
            st.session_state.chat_history.append({"role": "assistant", "content": full_welcome})
            st.rerun()

        # 4. Handle Summary/Revision Request
        elif intent.get("is_revision_request"):
            rev_reply = intent.get("reply", "You want to revise? Great idea!")
            
            if st.session_state.chosen_topic:
                try:
                    course = fetch_api(f"/api/course/{st.session_state.chosen_topic}")
                    state = fetch_api(f"/api/state/{st.session_state.chosen_topic}")
                    m_idx = state.get("current_module_index", 0)
                    l_idx = state.get("current_lesson_index", 0)
                    
                    current_module_data = course.get("modules", [])[m_idx]
                    submodules_covered = current_module_data.get("submodules", [])[:l_idx+1]
                    
                    summary_paragraphs = []
                    for sub in submodules_covered:
                        raw_content = sub.get("content", "")
                        sentences = [s.strip() for s in raw_content.replace('—', '.').split('.') if s.strip()]
                        if sentences:
                            summary_paragraphs.append(f"• **{sub.get('title', 'Lesson')}**: " + " ".join(sentences[:2]) + ".")
                    
                    summary_details = "\n\n".join(summary_paragraphs)
                    revision_block = f"📚 **Here is a quick recap of what we've covered in Module {m_idx + 1} so far:**\n\n{summary_details}"
                except Exception:
                    revision_block = "*(Unable to build live summary paragraph at this moment.)*"
            else:
                revision_block = "Pick a topic first to see your revision summary!"

            placeholder_text = f"{rev_reply}\n\n{revision_block}\n\nLet's keep moving forward! Answer the active challenge question when you are ready."
            st.session_state.chat_history.append({"role": "assistant", "content": placeholder_text})
            st.rerun()

        # 5. Process Answer Evaluation
        elif st.session_state.chosen_topic and st.session_state.current_q:
            q = st.session_state.current_q
            topic = st.session_state.chosen_topic

            payload = {"topic": topic, "question": q["question"], "correct_answer": q["correct_answer"], "user_answer": user_message}
            res = fetch_api("/api/evaluate-answer", "POST", payload)

            is_correct = res.get("is_correct", False)
            feedback_body = res.get("feedback", "")

            if "taking a quick nap" in feedback_body:
                feedback_body += "\n\n*(Your input wasn't evaluated. Type **retry** to load your current question again!)*"
                st.session_state.chat_history.append({"role": "assistant", "content": feedback_body})
                st.rerun()

            advance_res = fetch_api("/api/state/advance", "POST", {"topic": topic, "is_correct": True})
            
            if advance_res.get("status") == "advanced":
                state = fetch_api(f"/api/state/{topic}")
                course = fetch_api(f"/api/course/{topic}")
                
                next_mod_idx = state.get("current_module_index", 0)
                next_les_idx = state.get("current_lesson_index", 0)
                
                if next_mod_idx > st.session_state.current_module:
                    module_transition_text = f"🎉 **Module {st.session_state.current_module + 1} Complete!**\n\n*(Frontend Note: The Failed Lessons Revision Quiz loop will trigger here before letting the user enter Module {next_mod_idx + 1}.)*"
                    st.session_state.chat_history.append({"role": "assistant", "content": f"{feedback_body}\n\n{module_transition_text}"})
                    st.session_state.current_module = next_mod_idx
                
                next_mod = course["modules"][next_mod_idx]
                next_sub = next_mod["submodules"][next_les_idx]
                
                raw_content = next_sub.get("content", "")
                sentences = [s.strip() for s in raw_content.replace('—', '.').split('.') if s.strip()]
                shortened_fact = ". ".join(sentences[:2]) + "." if sentences else ""
                
                next_q_data = fetch_api("/api/generate-question", "POST", {"topic": topic})
                st.session_state.current_q = next_q_data

                next_q_text = f"{next_q_data.get('question')}"
                if next_q_data.get("type") == "multiple_choice":
                    next_q_text += "\n\n" + "  \n".join(next_q_data.get("options", []))
                elif next_q_data.get("type") == "true_false":
                    next_q_text += "\n\n*(True or False?)*"
                    
                if "taking a quick nap" in next_q_text or next_q_data.get("type") == "error":
                    next_q_text += "\n\n*(Type **retry** to attempt generating this question again!)*"

                if is_correct:
                    header_status = f"🎉 **Correct!** {feedback_body}"
                else:
                    header_status = f"❌ **Not quite!** {feedback_body}\n\n*The correct answer was:* `{q.get('correct_answer')}`"

                answer_text = (
                    f"{header_status}\n\n"
                    f"{get_fact_intro()} {shortened_fact}\n\n"
                    f"{get_playful_transition()}\n\n"
                    f"{next_q_text}"
                )
            else:
                if is_correct:
                    header_status = f"🎉 **Correct!** {feedback_body}"
                else:
                    header_status = f"❌ **Not quite!** {feedback_body}\n\n*The correct answer was:* `{q.get('correct_answer')}`"
                    
                answer_text = f"{header_status}\n\n🏆 **Course Complete!** You've finished the entire {topic.capitalize()} track.\n\nType **start from scratch** to choose your restart path!"
                st.session_state.current_q = None

            st.session_state.chat_history.append({"role": "assistant", "content": answer_text})
            st.rerun()

        else:
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": "I didn't quite catch that. Please tell me which topic you'd like to explore: Solar, Wind, Hydropower, or Geothermal."
            })
            st.rerun()