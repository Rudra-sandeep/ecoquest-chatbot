# 🌱 EcoQuest: Your Interactive Renewable Energy Companion

Welcome to EcoQuest! 🌍 This is a fun, interactive chatbot helper designed to teach you all about clean, renewable energy tracks (like Solar, Wind, Hydropower, and Geothermal) using quick quizzes and micro-lessons.

Whether you are a coding pro or a complete beginner ("noob"), this guide will help you get everything set up and running perfectly in just a few minutes!

---

## 🛠️ Step 0: Install Dependencies (DO THIS FIRST)

Before running anything, install the required backend and frontend packages:

```bash
cd ecoquest
pip install -r backend/requirements.txt
pip install -r frontend/requirements.txt
```

This ensures both the API and UI have everything they need before startup.

---

## 🛠️ Step 1: Choose Your Journey (How to Run the App)

You have two options to start the app. **Option A (Docker) is highly recommended** because it sets up the entire playground automatically with a single command!

### 🌟 Option A: The Easy Auto-Pilot Way (Docker)

This way is best because you don't need to manually install Python or Node.js. Docker handles everything inside an isolated container box.

1. **Open your terminal window.**
2. **Move inside the correct project directory** where your files live:

```bash
cd ecoquest
```

Wipe the slate clean and start the engine by copying and pasting this line:

```bash
docker-compose down --remove-orphans && docker-compose up --build -d
```

Watch the live background setup to make sure everything boots smoothly:

```bash
docker-compose logs -f
```

(When the logs quiet down, your app is officially alive!)

---

## 💻 Option B: The Manual Way (Without Docker)

If you prefer running things directly on your machine instead of using containers, you need to open two separate terminal windows:

### Window 1: Start the Backend API (Python)

```bash
cd ecoquest/backend
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Window 2: Start the Frontend UI (React)

```bash
cd ecoquest/frontend-react
npm install
npm run dev
```

---

## 🌐 Step 2: The "Cloud Workspace" Golden Rule (CRITICAL)

Are you running this project inside a cloud platform like GitHub Codespaces, Gitpod, AWS Cloud9, or Google IDX?

If yes, your web browser will block the frontend from talking to the backend automatically due to cloud security walls. You must open the communication gate manually:

* Look at the very bottom panel area of your workspace screen and click the Ports tab.
* Find Port 5173 (UI) and Port 8000 (API).
* Right-click **Private** under Port Visibility for both ports.
* Change them to **Public**.

💡 Why did we do this? This allows the frontend to communicate with the backend securely.

---

## 🧭 Step 3: Open the App and Play!

Once your ports are public, click the link for Port 5173 (or preview URL).

The EcoQuest dashboard will load.

Type **Solar** or **Wind** in the chat box to start!

---

## 🚑 Quick Troubleshooting for Common Glitches

❌ **Error: "Connection error: Failed to fetch"**
Fix: Backend is unreachable. Make Port 8000 Public in Ports panel.

❌ **Error: "Dockerfile: no such file or directory"**
Fix: You are in the wrong folder. Run `cd ecoquest` first.

---

## 🔄 Resetting Your Progress

Type `reset` in the chat anytime to restart your learning path.
