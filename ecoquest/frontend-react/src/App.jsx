import { useEffect, useMemo, useRef, useState } from "react";

const getApiUrl = () => {
  const configured = import.meta.env.VITE_API_URL?.trim();
  if (configured) return configured.replace(/\/$/, "");

  const hostname = window.location.hostname;
  if (hostname.includes("github.dev") || hostname.includes("app.github.dev")) {
    return `https://${hostname.replace("-5173", "-8000")}`;
  }

  return "";
};

const API_URL = getApiUrl();
const SESSIONS_KEY = "ecoquest_sessions";
const ACTIVE_KEY = "ecoquest_active_chat";

function getParticipationId() {
  const params = new URLSearchParams(window.location.search);
  const fromLink =
    params.get("participation_id") ||
    params.get("participationId") ||
    params.get("pid");
  const value = fromLink?.trim();
  return value || uuid();
}

const uuid = () =>
  window.crypto?.randomUUID?.() || `chat-${Math.random().toString(36).slice(2)}-${Date.now()}`;

const fetchAPI = async (endpoint, method = "GET", data = null) => {
  const options = { method, headers: { "Content-Type": "application/json" } };
  if (data) options.body = JSON.stringify(data);

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 60000);
  options.signal = controller.signal;

  try {
    const response = await fetch(`${API_URL}${endpoint}`, options);
    if (!response.ok) {
      const text = await response.text();
      throw new Error(text || `Backend request failed: ${response.statusText}`);
    }
    return response.json();
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error("Request timed out. The backend may still be starting — wait a few seconds and try again.");
    }
    throw error;
  } finally {
    window.clearTimeout(timeoutId);
  }
};

const STARTER_MESSAGE =
  "Hello! I'm EcoQuest, your renewable energy learning guide.\n\n" +
  "Type **Solar**, **Wind**, or **Hydro** to begin your guided learning session.";

const LEARN_ACTIONS = [
  { label: "Recap", command: "recap", icon: "history_edu" },
  { label: "Hint", command: "hint", icon: "lightbulb" },
  { label: "Retry", command: "retry", icon: "refresh" },
];

const CONTROL_ACTIONS = [
  { label: "Reset Module", command: "reset module", icon: "restart_alt" },
  { label: "Reset Track", command: "reset track", icon: "replay" },
];

const TOPIC_ICON_NAMES = {
  solar: "wb_sunny",
  wind: "air",
  hydro: "water_drop",
};

const QUICK_START = [
  { label: "Solar", command: "start solar", icon: "wb_sunny" },
  { label: "Wind", command: "start wind", icon: "air" },
  { label: "Hydro", command: "start hydro", icon: "water_drop" },
];

function Icon({ name, size = 20, filled = false, className = "" }) {
  return (
    <span
      className={`material-symbols-rounded ${className}`}
      style={{
        fontSize: size,
        fontVariationSettings: filled ? "'FILL' 1" : "'FILL' 0",
      }}
      aria-hidden="true"
    >
      {name}
    </span>
  );
}

function freshSession() {
  return {
    id: uuid(),
    backendSessionId: null,
    mode: "guided",
    title: "New chat",
    topic: null,
    moduleIndex: 0,
    lessonIndex: 0,
    stateLabel: "not_started",
    revisionPending: false,
    trackComplete: false,
    chatHistory: [{ role: "assistant", content: STARTER_MESSAGE }],
    updatedAt: Date.now(),
    createdAt: Date.now(),
  };
}

function createBootstrapState() {
  const session = freshSession();
  return { sessions: [session], activeId: session.id };
}

function deriveTitle(session) {
  if (session.topic) {
    const label = session.topic.charAt(0).toUpperCase() + session.topic.slice(1);
    return `${label} · Module ${session.moduleIndex + 1}`;
  }
  const firstUser = session.chatHistory.find((m) => m.role === "user");
  if (firstUser) return firstUser.content.slice(0, 42) + (firstUser.content.length > 42 ? "…" : "");
  return "New chat";
}

function getSessionIcon(session) {
  if (session.topic && TOPIC_ICON_NAMES[session.topic]) return TOPIC_ICON_NAMES[session.topic];
  return "chat_bubble_outline";
}

function formatRelativeTime(ts) {
  const diff = Date.now() - ts;
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(ts).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function MessageContent({ text }) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <>
      {parts.map((part, idx) => {
        if (part.startsWith("**") && part.endsWith("**")) {
          return <strong key={idx}>{part.slice(2, -2)}</strong>;
        }
        if (part.startsWith("`") && part.endsWith("`")) {
          return <code key={idx}>{part.slice(1, -1)}</code>;
        }
        return (
          <span key={idx} className="whitespace-pre-wrap">
            {part}
          </span>
        );
      })}
    </>
  );
}

function ChatSidebar({
  className = "",
  sessions,
  activeId,
  darkMode,
  participationId,
  onNewChat,
  onSelectChat,
  onDeleteChat,
  onToggleTheme,
  onClose,
}) {
  return (
    <aside className={`chat-sidebar ${className}`.trim()}>
      <div className="sidebar-top">
        <div className="sidebar-brand">
          <span className="sidebar-brand-icon">
            <Icon name="energy_savings_leaf" size={22} filled />
          </span>
          <span className="sidebar-brand-name">EcoQuest</span>
        </div>
        {onClose && (
          <button type="button" className="icon-btn sidebar-close-btn" onClick={onClose} aria-label="Close sidebar">
            <Icon name="left_panel_close" size={20} />
          </button>
        )}
      </div>

      <button type="button" className="new-chat-btn" onClick={onNewChat}>
        <Icon name="add" size={20} />
        New chat
      </button>

      <div className="chat-list-section">
        <p className="chat-list-label">Recent</p>
        <div className="chat-list">
          {sessions.map((session) => (
            <div key={session.id} className={`chat-list-item-wrap${session.id === activeId ? " active" : ""}`}>
              <button type="button" className="chat-list-item" onClick={() => onSelectChat(session.id)}>
                <span className="chat-list-icon">
                  <Icon name={getSessionIcon(session)} size={18} />
                </span>
                <span className="chat-list-text">
                  <span className="chat-list-title">{deriveTitle(session)}</span>
                  <span className="chat-list-time">{formatRelativeTime(session.updatedAt)}</span>
                </span>
              </button>
              {sessions.length > 1 && (
                <button
                  type="button"
                  className="chat-delete-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteChat(session.id);
                  }}
                  aria-label="Delete chat"
                >
                  <Icon name="delete_outline" size={18} />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="sidebar-bottom">
        <div className="participation-id-card">
          <span className="participation-id-label">Participation ID</span>
          <span className="participation-id-value">{participationId}</span>
        </div>
        <button type="button" className="sidebar-settings-btn" onClick={onToggleTheme}>
          <Icon name={darkMode ? "light_mode" : "dark_mode"} size={20} />
          <span>{darkMode ? "Light mode" : "Dark mode"}</span>
        </button>
      </div>
    </aside>
  );
}

const bootstrapState = createBootstrapState();

export default function App() {
  const [darkMode, setDarkMode] = useState(() => {
    const saved = localStorage.getItem("ecoquest_theme");
    if (saved) return saved === "dark";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  });

  const [sessions, setSessions] = useState(bootstrapState.sessions);
  const [activeId, setActiveId] = useState(bootstrapState.activeId);

  const [inputText, setInputText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(() => {
    const saved = localStorage.getItem("ecoquest_sidebar_open");
    return saved === null ? true : saved === "true";
  });

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const active = useMemo(
    () => sessions.find((s) => s.id === activeId) || sessions[0],
    [sessions, activeId]
  );

  const {
    chatHistory,
    topic,
    moduleIndex,
    lessonIndex,
    stateLabel,
    backendSessionId,
    mode,
  } = active;

  const userId = useMemo(() => getParticipationId(), []);

  useEffect(() => {
    localStorage.removeItem(SESSIONS_KEY);
    localStorage.removeItem(ACTIVE_KEY);
    localStorage.removeItem("ecoquest_session_id");
    localStorage.removeItem("ecoquest_user_id");
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
    localStorage.setItem("ecoquest_theme", darkMode ? "dark" : "light");
  }, [darkMode]);

  useEffect(() => {
    localStorage.setItem("ecoquest_sidebar_open", String(sidebarOpen));
  }, [sidebarOpen]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatHistory, isLoading, activeId]);

  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 128)}px`;
  }, [inputText]);

  const patchActive = (patch) => {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== activeId) return s;
        const next = { ...s, ...patch, updatedAt: Date.now() };
        next.title = deriveTitle(next);
        return next;
      })
    );
  };

  const startNewChat = () => {
    const created = freshSession();
    setSessions((prev) => [created, ...prev]);
    setActiveId(created.id);
    setSidebarOpen(false);
    inputRef.current?.focus();
  };

  const selectChat = (id) => {
    setActiveId(id);
    if (window.innerWidth <= 768) setSidebarOpen(false);
  };

  const deleteChat = (id) => {
    setSessions((prev) => {
      const filtered = prev.filter((s) => s.id !== id);
      if (!filtered.length) {
        const created = freshSession();
        setActiveId(created.id);
        return [created];
      }
      if (id === activeId) setActiveId(filtered[0].id);
      return filtered;
    });
  };

  const sendMessage = async (forcedMessage = null) => {
    const userMessage = (forcedMessage ?? inputText).trim();
    if (!userMessage || isLoading) return;

    if (!forcedMessage) setInputText("");
    setIsLoading(true);

    const nextHistory = [...chatHistory, { role: "user", content: userMessage }];
    patchActive({ chatHistory: nextHistory });

    try {
      const payload = {
        user_id: userId,
        session_id: backendSessionId,
        topic,
        mode,
        message: userMessage,
      };

      const data = await fetchAPI("/api/v1/chat/message", "POST", payload);

      patchActive({
        backendSessionId: data.session_id || backendSessionId,
        mode: data.mode || mode,
        topic: data.topic || topic,
        moduleIndex: data.current_module_index ?? moduleIndex,
        lessonIndex: data.current_lesson_index ?? lessonIndex,
        stateLabel: data.state || "learning",
        revisionPending: Boolean(data.revision_pending),
        trackComplete: Boolean(data.track_complete),
        chatHistory: [...nextHistory, { role: "assistant", content: data.reply || "No response." }],
      });
    } catch (error) {
      patchActive({
        chatHistory: [...nextHistory, { role: "assistant", content: `Connection error: ${error.message}` }],
      });
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  };

  const moduleProgress = topic ? Math.min(100, ((moduleIndex * 5 + lessonIndex + 1) / 15) * 100) : 0;

  return (
    <div className={`app-shell${sidebarOpen ? "" : " sidebar-closed"}`}>
      <ChatSidebar
        className="desktop-sidebar"
        sessions={sessions}
        activeId={activeId}
        darkMode={darkMode}
        participationId={userId}
        onNewChat={startNewChat}
        onSelectChat={selectChat}
        onDeleteChat={deleteChat}
        onToggleTheme={() => setDarkMode((v) => !v)}
        onClose={() => setSidebarOpen(false)}
      />

      {sidebarOpen && <div className="sidebar-overlay" onClick={() => setSidebarOpen(false)} />}
      {sidebarOpen && (
        <div className="sidebar-mobile">
          <ChatSidebar
            sessions={sessions}
            activeId={activeId}
            darkMode={darkMode}
            participationId={userId}
            onNewChat={startNewChat}
            onSelectChat={selectChat}
            onDeleteChat={deleteChat}
            onToggleTheme={() => setDarkMode((v) => !v)}
            onClose={() => setSidebarOpen(false)}
          />
        </div>
      )}

      {!sidebarOpen && (
        <button
          type="button"
          className="sidebar-reopen-btn"
          onClick={() => setSidebarOpen(true)}
          aria-label="Open sidebar"
        >
          <Icon name="left_panel_open" size={20} />
        </button>
      )}

      <div className="chat-main">
        <header className="chat-header">
          <div className="chat-header-left">
            {topic && (
              <span className="header-topic-icon">
                <Icon name={TOPIC_ICON_NAMES[topic] || "school"} size={20} filled />
              </span>
            )}
            <div>
              <div className="chat-header-title">{deriveTitle(active)}</div>
              <div className="chat-header-sub">
                {topic
                  ? `${topic.charAt(0).toUpperCase() + topic.slice(1)} · Module ${moduleIndex + 1} · Lesson ${lessonIndex + 1}`
                  : "Renewable energy learning assistant"}
              </div>
            </div>
          </div>
          <div className="chat-header-right">
            <div className="participation-id-pill">
              <span className="participation-id-label">ID</span>
              <span className="participation-id-value">{userId}</span>
            </div>
            {topic && (
              <div className="module-track">
                <div className="module-track-bar">
                  <div className="module-track-fill" style={{ width: `${moduleProgress}%` }} />
                </div>
                <span className="module-track-label">M{moduleIndex + 1} · L{lessonIndex + 1}</span>
              </div>
            )}
            <button type="button" onClick={() => setDarkMode((v) => !v)} className="icon-btn mobile-only" aria-label="Toggle theme">
              <Icon name={darkMode ? "light_mode" : "dark_mode"} size={22} />
            </button>
          </div>
        </header>

        <section className="chat-messages">
          <div className="chat-inner">
            {!topic && chatHistory.length <= 1 && (
              <div className="empty-state">
                <div className="empty-state-icon">
                  <Icon name="energy_savings_leaf" size={40} filled />
                </div>
                <h2 className="empty-state-title">What would you like to learn?</h2>
                <p className="empty-state-sub">
                  Start a guided session on renewable energy. Pick a topic or type in the box below.
                </p>
                <div className="quick-start-row">
                  {QUICK_START.map((item) => (
                    <button
                      key={item.command}
                      type="button"
                      className="quick-start-chip"
                      onClick={() => sendMessage(item.command)}
                      disabled={isLoading}
                    >
                      <Icon name={item.icon} size={18} />
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="message-list">
              {(!topic && chatHistory.length <= 1 ? [] : chatHistory).map((msg, idx) => (
                <div key={`${activeId}-${idx}`} className={`message-row ${msg.role}`}>
                  {msg.role === "assistant" && (
                    <div className="message-avatar assistant">
                      <Icon name="smart_toy" size={18} filled />
                    </div>
                  )}
                  <div className="message-stack">
                    <span className="message-sender">{msg.role === "assistant" ? "EcoQuest" : "You"}</span>
                    <div className={`message-bubble ${msg.role}`}>
                      <MessageContent text={msg.content} />
                    </div>
                  </div>
                  {msg.role === "user" && (
                    <div className="message-avatar user">
                      <Icon name="person" size={18} />
                    </div>
                  )}
                </div>
              ))}

              {isLoading && (
                <div className="message-row assistant">
                  <div className="message-avatar assistant">
                    <Icon name="smart_toy" size={18} filled />
                  </div>
                  <div className="message-stack">
                    <span className="message-sender">EcoQuest</span>
                    <div className="message-bubble assistant thinking">
                      <span className="typing-label">Thinking</span>
                      <span className="typing-dots inline">
                        <span /><span /><span />
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div ref={messagesEndRef} />
          </div>
        </section>

        <footer className="composer-wrap">
          <div className="composer-fade" aria-hidden="true" />
          <div className="composer-inner">
            {topic && !isLoading && (
              <div className="suggestion-row">
                {LEARN_ACTIONS.map((item) => (
                  <button key={item.command} type="button" className="suggestion-chip" onClick={() => sendMessage(item.command)} disabled={isLoading}>
                    <Icon name={item.icon} size={16} />
                    {item.label}
                  </button>
                ))}
                {CONTROL_ACTIONS.map((item) => (
                  <button
                    key={item.command}
                    type="button"
                    className="suggestion-chip subtle"
                    onClick={() => sendMessage(item.command)}
                    disabled={isLoading}
                  >
                    <Icon name={item.icon} size={16} />
                    {item.label}
                  </button>
                ))}
              </div>
            )}

            <div className={`composer${isLoading ? " disabled" : ""}`}>
              <textarea
                ref={inputRef}
                rows={1}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage();
                  }
                }}
                placeholder={
                  topic
                    ? "Type your answer or ask for a hint…"
                    : "Try Solar, Wind, or Hydro…"
                }
                className="composer-input"
                disabled={isLoading}
              />
              <button
                type="button"
                onClick={() => sendMessage()}
                disabled={isLoading || !inputText.trim()}
                className="send-btn"
                aria-label="Send message"
              >
                <Icon name="arrow_upward" size={20} />
              </button>
            </div>

            <p className="composer-hint">
              <Icon name="keyboard_return" size={14} />
              Enter to send · Shift+Enter for new line
            </p>
          </div>
        </footer>
      </div>
    </div>
  );
}
