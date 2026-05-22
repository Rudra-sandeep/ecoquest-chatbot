import streamlit as st
import requests
import os
import random
from intent import classify_intent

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

# --- UI Rendering ---
st.title("🌱 EcoQuest Chat")
if st.session_state.chosen_topic:
    st.caption(f"Current Topic: **{st.session_state.chosen_topic.capitalize()}** 🌍")
st.markdown("---")

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.write(message["content"])

user_message = st.chat_input("Send a message to EcoQuest...")

if user_message:
    user_message_clean = user_message.strip().lower()
    st.session_state.chat_history.append({"role": "user", "content": user_message})
    
    if user_message_clean == "reset" and st.session_state.chosen_topic:
        fetch_api("/api/state/reset", "POST", {"topic": st.session_state.chosen_topic})
        st.session_state.chat_history.append({"role": "assistant", "content": f"Progress for {st.session_state.chosen_topic} reset! Let's start fresh."})
        st.session_state.current_q = None
        st.rerun()

    with st.spinner("🤖 Thinking..."):
        intent = classify_intent(user_message)
        topic_keywords = {
            "solar": "solar",
            "wind": "wind",
            "hydropower": "hydropower",
            "hydro": "hydropower",
            "geothermal": "geothermal"
        }

        new_topic = None
        if intent.get("wants_to_switch") and intent.get("new_topic"):
            new_topic = intent["new_topic"].lower()
        elif st.session_state.chosen_topic is None and user_message_clean in topic_keywords:
            new_topic = topic_keywords[user_message_clean]

        if new_topic:
            st.session_state.chosen_topic = new_topic
            if intent.get("reply"):
                st.session_state.chat_history.append({"role": "assistant", "content": intent["reply"]})

            q_data = fetch_api("/api/generate-question", "POST", {"topic": new_topic})
            st.session_state.current_q = q_data

            q_text = f"{q_data.get('question')}"
            if q_data.get("type") == "multiple_choice":
                q_text += "\n\n" + "  \n".join(q_data.get("options", []))
            elif q_data.get("type") == "true_false":
                q_text += "\n\n*(True or False?)*"

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": f"Here is your first challenge for {new_topic.capitalize()}:\n\n{q_text}"
            })
            st.rerun()

        elif st.session_state.chosen_topic and st.session_state.current_q:
            q = st.session_state.current_q
            topic = st.session_state.chosen_topic

            payload = {"topic": topic, "question": q["question"], "correct_answer": q["correct_answer"], "user_answer": user_message}
            res = fetch_api("/api/evaluate-answer", "POST", payload)

            if res.get("is_correct"):
                advance_res = fetch_api("/api/state/advance", "POST", {"topic": topic, "is_correct": True})
                if advance_res.get("status") == "advanced":
                    next_q_data = fetch_api("/api/generate-question", "POST", {"topic": topic})
                    st.session_state.current_q = next_q_data

                    next_q_text = f"{next_q_data.get('question')}"
                    if next_q_data.get("type") == "multiple_choice":
                        next_q_text += "\n\n" + "  \n".join(next_q_data.get("options", []))
                    elif next_q_data.get("type") == "true_false":
                        next_q_text += "\n\n*(True or False?)*"

                    answer_text = (
                        f"🎉 Correct! {res.get('feedback')}\n\n"
                        f"Here is your next question:\n\n{next_q_text}"
                    )
                else:
                    answer_text = f"🎉 Correct! {res.get('feedback')}\n\n{advance_res.get('message')}"
            else:
                answer_text = (
                    f"Nice try! 👍\n\n{res.get('feedback')}\n\n"
                    f"*The correct answer is:* `{q.get('correct_answer')}`\n\n"
                    "Try again or type reset to restart."
                )

            st.session_state.chat_history.append({"role": "assistant", "content": answer_text})
            st.rerun()

        else:
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": "I didn't understand that. Please type Solar, Wind, Hydropower, or Geothermal to start."
            })
            st.rerun()