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
    """Returns a quick, natural transition phrase to introduce the next question."""
    transitions = [
        "Let's keep the momentum going! 🚀 Here is your next one:",
        "Ready for another challenge? 👀 Let's see how you do with this:",
        "Now let’s change gears a bit. 🔥 What do you think about this:",
        "Let's see if you can nail this one! 🧠",
        "Moving forward! ⚡ True or False or Multiple Choice, let's see:"
    ]
    return random.choice(transitions)

# --- 1. SESSION STATE INITIALIZATION ---
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant", 
            "content": (
                "Hey there! I’m EcoQuest 🌱\n\n"
                "I make learning about renewable energy fun through interactive questions, mini challenges, and quick games.\n\n"
                "You’ll learn how clean energy works, where it’s used, and why it’s important for the future of our planet.\n\n"
                "So, what renewable energy source would you like to explore today?\n\n"
                "☀️ **Solar Energy**\n"
                "🌬️ **Wind Energy** *(Coming Soon)*\n"
                "💧 **Hydropower** *(Coming Soon)*\n"
                "🌋 **Geothermal Energy** *(Coming Soon)*"
            )
        }
    ]
if "chosen_topic" not in st.session_state:
    st.session_state.chosen_topic = None
if "current_q" not in st.session_state:
    st.session_state.current_q = None

# --- 2. FETCH CURRENT STATE FROM BACKEND ---
course = fetch_api("/api/course")
state = fetch_api("/api/state")

modules = course.get("modules", [])
mod_idx = state.get("current_module_index", 0)
sub_idx = state.get("current_submodule_index", 0)
score = state.get("score", 0)

st.title("🌱 EcoQuest Chat")
st.caption(f"Current Score: {score} 🌟")
st.markdown("---")

# --- 3. RENDER ALL HISTORICAL CHAT MESSAGES ---
for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# --- 4. COURSE COMPLETION CHECK ---
if mod_idx >= len(modules):
    st.balloons()
    with st.chat_message("assistant"):
        st.write(f"🏆 **Course Complete! Final Score: {score}**\n\nType **'reset'** to start over.")
    
    user_input = st.chat_input("Type here...")
    if user_input and user_input.strip().lower() == "reset":
        fetch_api("/api/state/reset", "POST")
        st.session_state.clear()
        st.rerun()
    st.stop()

# --- 5. CHAT ENGINE PROCESSING LOOP ---
user_message = st.chat_input("Send a message to EcoQuest...")

if user_message:
    user_message_clean = user_message.strip().lower()
    
    # Global Reset Command
    if user_message_clean == "reset":
        fetch_api("/api/state/reset", "POST")
        st.session_state.clear()
        st.rerun()

    # PHASE 1: Initial Topic Selection
    elif st.session_state.chosen_topic is None:
        st.session_state.chat_history.append({"role": "user", "content": user_message})
        
        if "solar" in user_message_clean:
            st.session_state.chosen_topic = "solar"
            
            # Grab content details from backend database matching index values
            current_mod = modules[mod_idx]
            current_sub = current_mod["submodules"][sub_idx]
            
            with st.spinner("🤖 Thinking..."):
                q_data = fetch_api("/api/generate-question", "POST", {"content": current_sub["content"]})
                st.session_state.current_q = q_data
                
                # Format first challenge layout
                q_text = f"{q_data.get('question')}"
                if q_data.get("type") == "multiple_choice":
                    q_text += "\n\n" + "  \n".join(q_data.get("options", []))
                elif q_data.get("type") == "true_false":
                    q_text += "\n\n*(True or False?)*"

                welcome_and_question = (
                    "Awesome choice ☀️\n\n"
                    "Solar energy is one of the fastest-growing energy sources in the world. In fact, countries like Germany, China, and the United States use millions of solar panels to produce electricity without burning fossil fuels.\n\n"
                    f"Let’s start with something simple 👀\n\n"
                    f"{q_text}"
                )
                st.session_state.chat_history.append({"role": "assistant", "content": welcome_and_question})
        else:
            st.session_state.chat_history.append({
                "role": "assistant", 
                "content": "Right now, only **Solar Energy** is fully unlocked! Type **'Solar'** to dive into your first challenge."
            })
        st.rerun()

    # PHASE 2: Evaluate Answer + Instantly Append Next Question (Seamless Stream)
    else:
        q = st.session_state.current_q
        st.session_state.chat_history.append({"role": "user", "content": user_message})
        
        with st.spinner("Evaluating and preparing next step..."):
            # 1. Evaluate current answer
            payload = {
                "question": q["question"],
                "correct_answer": q["correct_answer"],
                "user_answer": user_message
            }
            res = fetch_api("/api/evaluate-answer", "POST", payload)
            is_correct = res.get("is_correct")
            
            # Format correction text cleanly based on your request preference
            if is_correct:
                feedback_block = f"🎉 **Correct! Great job!**\n\n{res.get('feedback')}"
            else:
                feedback_block = f"Nice try! 👍\n\n{res.get('feedback')}\n\n*The correct answer is actually:* `{q.get('correct_answer')}`"
            
            # 2. Advance the state inside backend database to pull next content references
            advance_res = fetch_api("/api/state/advance", "POST", {"is_correct": is_correct})
            
            # Fetch fresh index state references post advancement tracking
            updated_state = fetch_api("/api/state")
            next_mod_idx = updated_state.get("current_module_index", 0)
            next_sub_idx = updated_state.get("current_submodule_index", 0)
            
            # Check if this advancement triggered the end of the course completely
            if next_mod_idx >= len(modules):
                # Close out the message stream gracefully
                final_text = f"{feedback_block}\n\n🏆 **Course Complete! Final Score: {updated_state.get('score')}**\n\nType **'reset'** to restart."
                st.session_state.chat_history.append({"role": "assistant", "content": final_text})
                st.session_state.current_q = None
                st.rerun()
                
            next_mod = modules[next_mod_idx]
            next_sub = next_mod["submodules"][next_sub_idx]
            
            # 3. Pull out ONLY the first 2 sentences from the next lesson data to keep walls of text away
            raw_content = next_sub["content"]
            sentences = [s.strip() for s in raw_content.replace('—', '.').split('.') if s.strip()]
            shortened_fact = ". ".join(sentences[:2]) + "."
            
            fact_block = f"\n\n💡 **Did you know?** {shortened_fact}"
            
            # 4. Instantly generate the NEXT challenge question behind the scenes
            next_q_data = fetch_api("/api/generate-question", "POST", {"content": next_sub["content"]})
            st.session_state.current_q = next_q_data
            
            next_q_text = f"{next_q_data.get('question')}"
            if next_q_data.get("type") == "multiple_choice":
                next_q_text += "\n\n" + "  \n".join(next_q_data.get("options", []))
            elif next_q_data.get("type") == "true_false":
                next_q_text += "\n\n*(True or False?)*"
            
            # 5. Piece them together flawlessly into ONE conversational layout response
            playful_transition = get_playful_transition()
            
            complete_bot_response = (
                f"{feedback_block}"
                f"{fact_block}\n\n"
                f"{playful_transition}\n\n"
                f"{next_q_text}"
            )
            
            st.session_state.chat_history.append({"role": "assistant", "content": complete_bot_response})
            
        st.rerun()