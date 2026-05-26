import { useState, useRef, useEffect } from 'react';

// Automatically resolve API URL based on environment (handling Codespaces/Local environments seamlessly)
const getApiUrl = () => {
  const hostname = window.location.hostname;
  // If running in a codespace, dynamically replace the host URL to reach the forwarded backend API
  if (hostname.includes('github.dev') || hostname.includes('app.github.dev')) {
    return `https://${hostname.replace('-5173', '-8000')}`;
  }
  return import.meta.env.VITE_API_URL || "http://localhost:8000";
};

const API_URL = getApiUrl();

const fetchAPI = async (endpoint, method = "GET", data = null) => {
  const options = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (data) options.body = JSON.stringify(data);
  const res = await fetch(`${API_URL}${endpoint}`, options);
  if (!res.ok) throw new Error(`Backend connection failed: ${res.statusText}`);
  return res.json();
};

const getPlayfulTransition = () => {
  const transitions = [
    "Let's keep the momentum going! 🚀 Here is your next one:",
    "Ready for another challenge? 👀 Let's see how you do with this:",
    "Now let’s change gears a bit. 🔥 What do you think about this:",
    "Let's see if you can nail this one! 🧠",
    "Moving forward! ⚡ Let's see:"
  ];
  return transitions[Math.floor(Math.random() * transitions.length)];
};

const getFactIntro = () => {
  const intros = [
    "💡 Did you know?",
    "🧠 Fun fact:",
    "🌍 Here is an interesting detail:",
    "⚡ Quick insight:",
    "🔍 Something to think about:"
  ];
  return intros[Math.floor(Math.random() * intros.length)];
};

export default function App() {
  const [darkMode, setDarkMode] = useState(true);
  const [inputText, setInputText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  // State Replicating Streamlit Session State
  const [chatHistory, setChatHistory] = useState([
    {
      role: "assistant",
      content: "Hey there! I’m EcoQuest 🌱\n\nI make learning about renewable energy fun through interactive questions, mini challenges, and quick games.\n\nSo, what renewable energy source would you like to explore today?\n\n☀️ **Solar Energy**\n🌬️ **Wind Energy**\n💧 **Hydropower**\n🌋 **Geothermal Energy"
    }
  ]);
  const [chosenTopic, setChosenTopic] = useState(null);
  const [currentQ, setCurrentQ] = useState(null);
  const [currentModule, setCurrentModule] = useState(0);
  const [currentLesson, setCurrentLesson] = useState(0);
  const [awaitingResetChoice, setAwaitingResetChoice] = useState(false);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatHistory]);

  // Sync state header
  useEffect(() => {
    if (chosenTopic && !awaitingResetChoice) {
      fetchAPI(`/api/state/${chosenTopic}`).then(state => {
        setCurrentModule(state.current_module_index);
        setCurrentLesson(state.current_lesson_index);
      }).catch(console.error);
    }
  }, [chosenTopic, chatHistory, awaitingResetChoice]);

  const handleSend = async () => {
    if (!inputText.trim() || isLoading) return;
    
    const userMessage = inputText.trim();
    const userMessageClean = userMessage.toLowerCase();
    setInputText("");
    setIsLoading(true);

    const newHistory = [...chatHistory, { role: "user", content: userMessage }];
    setChatHistory(newHistory);

    try {
      // SYSTEM COMMAND: Global Hard Reset Bypass
      if (userMessageClean === "reset" && chosenTopic) {
        await fetchAPI("/api/state/reset", "POST", { topic: chosenTopic, mode: "total" });
        setChatHistory([...newHistory, { role: "assistant", content: `Progress for ${chosenTopic.charAt(0).toUpperCase() + chosenTopic.slice(1)} reset! Let's start fresh.` }]);
        setCurrentQ(null);
        setIsLoading(false);
        return;
      }

      // SYSTEM COMMAND: Retry connection
      if (userMessageClean === "retry" && chosenTopic) {
        const qData = await fetchAPI("/api/generate-question", "POST", { topic: chosenTopic });
        setCurrentQ(qData);
        let qText = qData.question;
        if (qData.type === "multiple_choice") qText += "\n\n" + qData.options.join("\n");
        else if (qData.type === "true_false") qText += "\n\n*(True or False?)*";

        if (qText.includes("taking a quick nap") || qData.type === "error") {
          qText += "\n\n*(Type **retry** to attempt generating this question again!)*";
        }
        setChatHistory([...newHistory, { role: "assistant", content: `Let's try that again!\n\n${qText}` }]);
        setIsLoading(false);
        return;
      }

      // SYSTEM ROUTING: Dynamic Reset Confirmation
      if (awaitingResetChoice && chosenTopic) {
        let res;
        if (userMessageClean.includes("1") || userMessageClean.includes("current")) {
          res = await fetchAPI("/api/state/reset", "POST", { topic: chosenTopic, mode: "module" });
          setAwaitingResetChoice(false);
        } else if (userMessageClean.includes("2") || userMessageClean.includes("all over") || userMessageClean.includes("scratch")) {
          res = await fetchAPI("/api/state/reset", "POST", { topic: chosenTopic, mode: "total" });
          setAwaitingResetChoice(false);
        } else {
          setChatHistory([...newHistory, { role: "assistant", content: "Please select a valid option:\nType **1** to restart your current module.\nType **2** to start the entire course from the beginning." }]);
          setIsLoading(false);
          return;
        }

        const qData = await fetchAPI("/api/generate-question", "POST", { topic: chosenTopic });
        setCurrentQ(qData);
        let qText = qData.question;
        if (qData.type === "multiple_choice") qText += "\n\n" + qData.options.join("\n");
        else if (qData.type === "true_false") qText += "\n\n*(True or False?)*";

        setChatHistory([...newHistory, { role: "assistant", content: `🔄 ${res.message}\n\nHere is your challenge:\n\n${qText}` }]);
        setIsLoading(false);
        return;
      }

      // 1. Check user intent
      const intent = await fetchAPI("/api/intent", "POST", { user_text: userMessage });
      const newTopic = intent.new_topic;

      if (intent.reply && intent.reply.includes("api isnt working")) {
        setChatHistory([...newHistory, { role: "assistant", content: intent.reply + "\n\n*(Type **retry** to check the connection again!)*" }]);
        setIsLoading(false);
        return;
      }

      // 2. Intercept Reset Intent
      if (intent.is_reset_intent && chosenTopic) {
        setAwaitingResetChoice(true);
        setChatHistory([...newHistory, { role: "assistant", content: "I can absolutely help you start fresh! How would you like to handle this? 🤔\n\n👉 **Option 1**: Take me back to **Lesson 1 of my current module**.\n👉 **Option 2**: Start the **entire course all over again** (Module 1, Lesson 1).\n\n*Reply with **1** or **2** to choose your path!*" }]);
        setIsLoading(false);
        return;
      }

      // 3. Handle Topic Selection
      if (intent.is_topic_selection && newTopic) {
        setChosenTopic(newTopic);
        const stateRes = await fetchAPI(`/api/state/${newTopic}`);
        const courseRes = await fetchAPI(`/api/course/${newTopic}`);
        const modIdx = stateRes.current_module_index || 0;
        const modTitle = courseRes.modules[modIdx]?.title || `Module ${modIdx + 1}`;

        const qData = await fetchAPI("/api/generate-question", "POST", { topic: newTopic });
        setCurrentQ(qData);

        let qText = qData.question;
        if (qData.type === "multiple_choice") qText += "\n\n" + qData.options.join("\n");
        else if (qData.type === "true_false") qText += "\n\n*(True or False?)*";

        if (qText.includes("taking a quick nap") || qData.type === "error") {
            qText += "\n\n*(Type **retry** to attempt generating this question again!)*";
        }

        const replyText = intent.reply || `Great choice! Let's dive into ${newTopic}.`;
        const fullWelcome = `${replyText}\n\nLet's start with **Module ${modIdx + 1}: ${modTitle}**.\n\nHere is your first challenge:\n\n${qText}`;
        
        setChatHistory([...newHistory, { role: "assistant", content: fullWelcome }]);
        setIsLoading(false);
        return;
      }

      // 4. Handle Revision Request
      if (intent.is_revision_request) {
        let revisionBlock = "Pick a topic first to see your revision summary!";
        if (chosenTopic) {
          try {
            const courseRes = await fetchAPI(`/api/course/${chosenTopic}`);
            const stateRes = await fetchAPI(`/api/state/${chosenTopic}`);
            const mIdx = stateRes.current_module_index;
            const lIdx = stateRes.current_lesson_index;
            
            const currentModuleData = courseRes.modules[mIdx];
            const submodulesCovered = currentModuleData.submodules.slice(0, lIdx + 1);
            
            let summaryParagraphs = submodulesCovered.map(sub => {
              const sentences = sub.content.replace('—', '.').split('.').map(s => s.trim()).filter(s => s);
              return `• **${sub.title || 'Lesson'}**: ${sentences.slice(0, 2).join(' ')}.`;
            });
            
            revisionBlock = `📚 **Here is a quick recap of what we've covered in Module ${mIdx + 1} so far:**\n\n${summaryParagraphs.join('\n\n')}`;
          } catch (e) {
            revisionBlock = "*(Unable to build live summary paragraph at this moment.)*";
          }
        }
        const placeholderText = `${intent.reply || "You want to revise? Great idea!"}\n\n${revisionBlock}\n\nLet's keep moving forward! Answer the active challenge question when you are ready.`;
        setChatHistory([...newHistory, { role: "assistant", content: placeholderText }]);
        setIsLoading(false);
        return;
      }

      // 5. Process Answer Evaluation
      if (chosenTopic && currentQ) {
        const payload = { topic: chosenTopic, question: currentQ.question, correct_answer: currentQ.correct_answer, user_answer: userMessage };
        const evalRes = await fetchAPI("/api/evaluate-answer", "POST", payload);
        
        const isCorrect = evalRes.is_correct || false;
        let feedbackBody = evalRes.feedback || "";

        if (feedbackBody.includes("taking a quick nap")) {
          feedbackBody += "\n\n*(Your input wasn't evaluated. Type **retry** to load your current question again!)*";
          setChatHistory([...newHistory, { role: "assistant", content: feedbackBody }]);
          setIsLoading(false);
          return;
        }

        const advanceRes = await fetchAPI("/api/state/advance", "POST", { topic: chosenTopic, is_correct: true });
        
        let answerText = "";
        let headerStatus = isCorrect ? `🎉 **Correct!** ${feedbackBody}` : `❌ **Not quite!** ${feedbackBody}\n\n*The correct answer was:* \`${currentQ.correct_answer}\``;

        if (advanceRes.status === "advanced") {
          const stateRes = await fetchAPI(`/api/state/${chosenTopic}`);
          const courseRes = await fetchAPI(`/api/course/${chosenTopic}`);
          const nextModIdx = stateRes.current_module_index;
          const nextLesIdx = stateRes.current_lesson_index;

          let moduleTransitionText = "";
          if (nextModIdx > currentModule) {
            moduleTransitionText = `\n\n🎉 **Module ${currentModule + 1} Complete!**\n\n*(Frontend Note: The Failed Lessons Revision Quiz loop will trigger here before letting the user enter Module ${nextModIdx + 1}.)*\n\n`;
            setCurrentModule(nextModIdx);
          }

          const rawContent = courseRes.modules[nextModIdx].submodules[nextLesIdx].content;
          const sentences = rawContent.replace('—', '.').split('.').map(s => s.trim()).filter(s => s);
          const shortenedFact = sentences.length > 0 ? sentences.slice(0, 2).join('. ') + "." : "";

          const nextQData = await fetchAPI("/api/generate-question", "POST", { topic: chosenTopic });
          setCurrentQ(nextQData);

          let nextQText = nextQData.question;
          if (nextQData.type === "multiple_choice") nextQText += "\n\n" + nextQData.options.join("\n");
          else if (nextQData.type === "true_false") nextQText += "\n\n*(True or False?)*";

          answerText = `${headerStatus}${moduleTransitionText}\n\n${getFactIntro()} ${shortenedFact}\n\n${getPlayfulTransition()}\n\n${nextQText}`;
        } else {
          answerText = `${headerStatus}\n\n🏆 **Course Complete!** You've finished the entire ${chosenTopic} track.\n\nType **start from scratch** to choose your restart path!`;
          setCurrentQ(null);
        }

        setChatHistory([...newHistory, { role: "assistant", content: answerText }]);
      } else {
        setChatHistory([...newHistory, { role: "assistant", content: "I didn't quite catch that. Please tell me which topic you'd like to explore: Solar, Wind, Hydropower, or Geothermal." }]);
      }

    } catch (e) {
      setChatHistory([...newHistory, { role: "assistant", content: `❌ Connection error: ${e.message}` }]);
    }
    
    setIsLoading(false);
  };

  return (
    <div className={darkMode ? "dark h-full w-full" : "h-full w-full"}>
      <div className="flex h-screen w-full bg-white dark:bg-[#131314] text-gray-900 dark:text-gray-100 font-sans transition-colors duration-200 overflow-hidden">
        
        {/* Gemini Sidebar Structure */}
        <aside className="hidden md:flex flex-col w-64 bg-[#f0f4f9] dark:bg-[#1e1f20] p-4 flex-none justify-between border-r dark:border-transparent">
          <div className="space-y-6">
            <div className="flex items-center space-x-2 px-2 py-1">
              <span className="text-2xl">🌱</span>
              <span className="font-semibold text-sm tracking-tight uppercase opacity-80">EcoQuest Workspace</span>
            </div>
            {chosenTopic && !awaitingResetChoice && (
              <div className="p-3 bg-white dark:bg-[#131314] rounded-xl space-y-2 shadow-sm border border-gray-200/50 dark:border-transparent">
                <p className="text-[10px] text-gray-400 font-bold uppercase tracking-wider">Current Progress</p>
                <div className="text-xs space-y-1 text-gray-600 dark:text-gray-300">
                  <p>📖 Track: <span className="font-semibold capitalize text-blue-500">{chosenTopic}</span></p>
                  <p>🎯 Module: <span className="font-semibold">{currentModule + 1}</span></p>
                  <p>📝 Lesson: <span className="font-semibold">{currentLesson + 1}</span></p>
                </div>
              </div>
            )}
          </div>
          <button 
            onClick={() => setDarkMode(!darkMode)}
            className="w-full flex items-center justify-center space-x-2 p-3 rounded-xl bg-gray-200/60 dark:bg-[#131314] hover:bg-gray-300/50 dark:hover:bg-gray-800 transition-colors text-xs font-medium"
          >
            <span>{darkMode ? '☀️ Switch to Light' : '🌙 Switch to Dark'}</span>
          </button>
        </aside>

        {/* Main Interface Window */}
        <div className="flex flex-col flex-1 h-full min-w-0 relative">
          
          {/* Header Mobile / Info Bar */}
          <header className="flex-none p-4 flex items-center justify-between border-b dark:border-gray-800 border-gray-100 md:border-none">
            <div className="flex items-center space-x-2 md:hidden">
              <span className="text-xl">🌱</span>
              <h1 className="text-md font-semibold tracking-tight">EcoQuest Chat</h1>
            </div>
            <div className="hidden md:block text-xs text-gray-400 font-medium">
              Connected Endpoint: <span className="text-green-500 font-mono">{API_URL}</span>
            </div>
            <button 
              onClick={() => setDarkMode(!darkMode)}
              className="md:hidden p-2 rounded-full hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            >
              {darkMode ? '☀️' : '🌙'}
            </button>
          </header>

          {/* Chat Stream (Max-width aligned with Standard Gemini viewport widths) */}
          <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6 space-y-8 w-full max-w-3xl mx-auto min-h-0">
            {chatHistory.map((msg, idx) => (
              <div key={idx} className={`flex w-full ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`flex items-start space-x-4 max-w-[85%] ${msg.role === 'user' ? 'flex-row-reverse space-x-reverse' : ''}`}>
                  <div className={`flex-none w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold select-none shadow-sm ${msg.role === 'user' ? 'bg-blue-600 text-white' : 'bg-[#e8f0fe] dark:bg-[#1a233a] text-blue-600'}`}>
                    {msg.role === 'user' ? 'U' : '🤖'}
                  </div>
                  <div className="flex flex-col min-w-0">
                    <div 
                      className={`rounded-2xl px-5 py-3.5 text-[15px] whitespace-pre-wrap leading-relaxed break-words ${
                        msg.role === 'user' 
                          ? 'bg-blue-600 text-white rounded-tr-none' 
                          : 'bg-[#f0f4f9] dark:bg-[#1e1f20] text-gray-800 dark:text-gray-200 rounded-tl-none'
                      }`}
                    >
                      {msg.content.split('**').map((text, i) => i % 2 === 1 ? <strong key={i} className="font-bold text-blue-600 dark:text-blue-400">{text}</strong> : text)}
                    </div>
                  </div>
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="flex justify-start">
                <div className="flex items-start space-x-4 max-w-[85%]">
                  <div className="flex-none w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold bg-[#e8f0fe] dark:bg-[#1a233a] text-blue-600">
                    🤖
                  </div>
                  <div className="bg-[#f0f4f9] dark:bg-[#1e1f20] rounded-2xl rounded-tl-none px-5 py-4 flex space-x-1.5 items-center">
                    <div className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full animate-bounce"></div>
                    <div className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0.15s' }}></div>
                    <div className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0.3s' }}></div>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Fixed Floating Input Area */}
          <div className="flex-none px-4 pb-6 w-full max-w-3xl mx-auto bg-transparent">
            <div className="relative flex items-center bg-[#f0f4f9] dark:bg-[#1e1f20] rounded-full pl-6 pr-2.5 py-1.5 border border-transparent focus-within:border-gray-300 dark:focus-within:border-gray-700 shadow-sm transition-all">
              <input 
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                placeholder="Ask a question or answer the active quiz challenge..."
                className="flex-1 bg-transparent border-none outline-none text-gray-900 dark:text-gray-100 py-3.5 text-[15px] pr-2 placeholder-gray-500"
                disabled={isLoading}
              />
              <button 
                onClick={handleSend}
                disabled={isLoading || !inputText.trim()}
                className="flex-none bg-white dark:bg-black text-black dark:text-white rounded-full w-11 h-11 flex items-center justify-center hover:bg-gray-200 dark:hover:bg-gray-800 disabled:opacity-40 disabled:hover:bg-white dark:disabled:hover:bg-black shadow-sm transition-all"
              >
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M5 12H19M19 12L13 6M19 12L13 18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              </button>
            </div>
            <p className="text-center text-[10px] text-gray-400/80 mt-3 tracking-wide">
              EcoQuest can make mistakes. Progress saves automatically.
            </p>
          </div>

        </div>
      </div>
    </div>
  );
}
