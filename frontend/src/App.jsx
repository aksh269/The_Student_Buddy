import { useEffect, useRef, useState, useCallback } from "react";
import ChatInput from "./components/ChatInput.jsx";
import ChatMessage from "./components/ChatMessage.jsx";
import EventsPanel from "./components/EventsPanel.jsx";
import LoginModal from "./components/LoginModal.jsx";
import UserManagementModal from "./components/UserManagementModal.jsx";
import DocumentManager from "./components/DocumentManager.jsx";
import {
  checkHealth,
  streamChat,
  getSessions,
  getSessionHistory,
  deleteSession,
  getCurrentUser,
  getStoredUser,
  logoutUser,
} from "./api/client.js";
import "./styles.css";

let idCounter = 0;
const nextId = () => `msg-${++idCounter}`;
const generateSessionId = () => `chat-${Date.now().toString(36)}-${Math.random().toString(36).substring(2, 7)}`;

export default function App() {
  const [connected, setConnected] = useState(null);
  const [currentUser, setCurrentUser] = useState(getStoredUser());
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isUserMgmtOpen, setIsUserMgmtOpen] = useState(false);
  const [activeView, setActiveView] = useState("chat"); // "chat" | "kb"

  const [sessions, setSessions] = useState([]);
  const [sessionTitles, setSessionTitles] = useState({});
  const [currentSessionId, setCurrentSessionId] = useState(generateSessionId());
  const [messages, setMessages] = useState([]);
  const [streamingSessions, setStreamingSessions] = useState(new Set());
  const [sidebarTab, setSidebarTab] = useState("chats"); // "chats" | "events"
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const scrollRef = useRef(null);
  const abortRef = useRef(null);
  const isCurrentStreaming = streamingSessions.has(currentSessionId);

  const isAdmin = currentUser?.role === "admin";

  useEffect(() => {
    checkHealth().then(setConnected);
    getCurrentUser().then((user) => {
      if (user) {
        setCurrentUser(user);
      }
    });
  }, []);

  useEffect(() => {
    loadSessions();
  }, [currentUser]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const loadSessions = () => {
    getSessions().then(async (fetched) => {
      const sorted = (fetched || []).sort().reverse();
      setSessions(sorted);

      const titles = {};
      await Promise.all(
        sorted.map(async (id) => {
          const history = await getSessionHistory(id);
          const firstUserMsg = history.find((h) => h.role === "user");
          if (firstUserMsg && firstUserMsg.content) {
            const text = firstUserMsg.content;
            titles[id] = text.length > 30 ? text.substring(0, 30) + "..." : text;
          } else {
            titles[id] = `Chat ${id.slice(5, 13)}`;
          }
        })
      );
      setSessionTitles(titles);
    });
  };

  const handleNewChat = () => {
    setCurrentSessionId(generateSessionId());
    setMessages([]);
    setSidebarTab("chats");
    setActiveView("chat");
  };

  const handleSelectSession = async (id) => {
    setCurrentSessionId(id);
    setSidebarTab("chats");
    setActiveView("chat");
    const history = await getSessionHistory(id);
    const formatted = history.map((h, i) => ({
      id: `hist-${i}`,
      role: h.role,
      text: h.content,
      status: "done",
    }));
    setMessages(formatted);
  };

  const handleDeleteSession = async (e, id) => {
    e.stopPropagation();
    await deleteSession(id);
    setSessions((prev) => prev.filter((s) => s !== id));
    if (currentSessionId === id) {
      handleNewChat();
    }
  };

  const handleLoginSuccess = (user) => {
    setCurrentUser(user);
    handleNewChat();
  };

  const handleLogout = async () => {
    await logoutUser();
    setCurrentUser(null);
    setActiveView("chat");
    handleNewChat();
  };

  const handleStop = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, []);

  const handleSubmit = useCallback(
    async (query) => {
      if (isCurrentStreaming) return;
      const capturedSessionId = currentSessionId;
      const controller = new AbortController();
      abortRef.current = controller;

      const userMsg = { id: nextId(), role: "user", text: query };
      const assistantId = nextId();
      const assistantMsg = {
        id: assistantId,
        role: "assistant",
        text: "",
        status: "waiting-first-token",
        sources: [],
        retrievedCount: null,
        originalQuery: query,
        clarificationOptions: [],
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setStreamingSessions((prev) => new Set(prev).add(capturedSessionId));

      const updateAssistant = (patch) => {
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantId ? { ...m, ...patch } : m))
        );
      };

      try {
        await streamChat(
          {
            query,
            session_id: capturedSessionId,
          },
          {
            onRetrieval: (data) => {
              updateAssistant({
                sources: data.documents || [],
                retrievedCount: data.count,
              });
            },
            onToken: (data) => {
              setMessages((prev) =>
                prev.map((m) => {
                  if (m.id !== assistantId) return m;
                  const newText = (m.text || "") + data.text;
                  return {
                    ...m,
                    text: newText,
                    status: "streaming",
                  };
                })
              );
            },
            onFinal: (data) => {
              updateAssistant({
                text: data.answer,
                status: "done",
                clarificationOptions: data.clarification_options || [],
              });
              loadSessions();
            },
            onError: (data) => {
              updateAssistant({
                status: "error",
                error: data.message ?? "The assistant returned an error.",
              });
            },
          },
          controller.signal
        );
      } catch (err) {
        if (err && err.name === "AbortError") {
          updateAssistant({ status: "done" });
        } else {
          updateAssistant({
            status: "error",
            error: "Could not reach the server or model endpoint. Please check your connection and try again.",
          });
        }
      } finally {
        abortRef.current = null;
        setStreamingSessions((prev) => {
          const next = new Set(prev);
          next.delete(capturedSessionId);
          return next;
        });
      }
    },
    [currentSessionId, isCurrentStreaming, messages.length]
  );

  return (
    <div className="app-shell">
      {/* Sidebar for Sessions and Campus Events */}
      <aside className={`sidebar ${mobileSidebarOpen ? "sidebar-open" : ""}`}>
        {/* Sidebar Mode Tabs */}
        <div className="sidebar-tabs" role="tablist">
          <button
            role="tab"
            aria-selected={sidebarTab === "chats"}
            className={`sidebar-tab-btn ${sidebarTab === "chats" ? "active" : ""}`}
            onClick={() => {
              setSidebarTab("chats");
              setActiveView("chat");
            }}
          >
            <span aria-hidden="true">💬</span> Chats
          </button>
          <button
            role="tab"
            aria-selected={sidebarTab === "events"}
            className={`sidebar-tab-btn ${sidebarTab === "events" ? "active" : ""}`}
            onClick={() => setSidebarTab("events")}
          >
            <span aria-hidden="true">🎪</span> Events
            <span className="tab-badge-live">Live</span>
          </button>
        </div>

        {sidebarTab === "chats" ? (
          <>
            <div className="sidebar-header">
              <button className="new-chat-btn" onClick={handleNewChat}>
                <span aria-hidden="true">➕</span> New Chat
              </button>
            </div>
            <div className="session-list">
              {sessions.map((id) => (
                <div
                  key={id}
                  className={`session-item ${id === currentSessionId ? "active" : ""}`}
                  onClick={() => handleSelectSession(id)}
                >
                  <span className="session-title">{sessionTitles[id] || `Chat ${id.slice(5, 13)}`}</span>
                  <button
                    className="delete-session-btn"
                    onClick={(e) => handleDeleteSession(e, id)}
                    title="Delete Chat"
                  >
                    ×
                  </button>
                </div>
              ))}
              {sessions.length === 0 && <div className="no-sessions">No previous chats</div>}
            </div>
          </>
        ) : (
          <EventsPanel />
        )}

        <div className="sidebar-footer">
          <span
            className={`status-badge ${
              connected === null ? "status-checking" : connected ? "status-connected" : "status-disconnected"
            }`}
            role="status"
          >
            <span className="status-dot" />
            {connected === null ? "Checking…" : connected ? "Connected" : "Disconnected"}
          </span>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="main-content">
        <header className="app-header">
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={() => setMobileSidebarOpen((v) => !v)}
            aria-label="Toggle navigation menu"
          >
            ☰
          </button>
          <div className="brand" onClick={() => setActiveView("chat")} style={{ cursor: "pointer" }}>
            <span className="brand-mark" aria-hidden="true">🎓</span>
            <span className="brand-name">StudentBuddy</span>
            <span className="brand-tagline">Academic & Campus AI Assistant</span>
          </div>

          <div className="header-actions">
            {/* Admin Knowledge Base & User Mgmt Badges */}
            {isAdmin && (
              <>
                <button
                  className={`header-admin-btn ${activeView === "kb" ? "active" : ""}`}
                  onClick={() => setActiveView(activeView === "kb" ? "chat" : "kb")}
                  title="Manage Knowledge Base & Vector Database"
                >
                  <span aria-hidden="true">📚</span>
                  <span>Knowledge Base</span>
                </button>

                <button
                  className="header-admin-btn"
                  onClick={() => setIsUserMgmtOpen(true)}
                  title="User Accounts & Roles"
                >
                  <span aria-hidden="true">👥</span>
                  <span>Users</span>
                </button>
              </>
            )}

            <button
              className={`header-event-toggle ${sidebarTab === "events" ? "active" : ""}`}
              onClick={() => setSidebarTab(sidebarTab === "events" ? "chats" : "events")}
              title="Toggle Campus Events Panel"
            >
              <span aria-hidden="true">🎪</span>
              <span>{sidebarTab === "events" ? "Back to Chats" : "Events"}</span>
            </button>

            {/* Auth Profile / Login Button */}
            {currentUser ? (
              <div className="user-profile-pill">
                <span className="user-avatar-icon">👤</span>
                <span className="user-pill-name">{currentUser.username}</span>
                <span className={`user-pill-role ${isAdmin ? "pill-admin" : "pill-user"}`}>
                  {isAdmin ? "Admin" : "Student"}
                </span>
                <button className="user-logout-btn" onClick={handleLogout} title="Sign Out">
                  Sign Out
                </button>
              </div>
            ) : (
              <button className="header-login-btn" onClick={() => setIsLoginOpen(true)}>
                <span>🔐 Sign In</span>
              </button>
            )}
          </div>
        </header>

        {/* View Switching: Knowledge Base vs Chat Area */}
        {activeView === "kb" && isAdmin ? (
          <DocumentManager onClose={() => setActiveView("chat")} />
        ) : (
          <>
            <main className="chat-area" ref={scrollRef}>
              {messages.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-hero-icon" aria-hidden="true">🎓</div>
                  <h1>Ask StudentBuddy anything about coursework & campus</h1>
                  <p className="empty-subtitle">Get grounded answers pulled from your academic documents.</p>

                  <div className="about-chatbot-card">
                    <div className="about-badge">
                      <span className="about-badge-sparkle" aria-hidden="true">✨</span>
                      <span>About StudentBuddy</span>
                    </div>
                    <h2 className="about-card-title">Your AI Academic & Campus Companion</h2>
                    <p className="about-card-text">
                      <strong>StudentBuddy</strong> helps DA-IICT / DAU students navigate university life effortlessly.
                      Ask about course curricula, grading policies, prerequisite rules, registration procedures, and campus resources — with verified answers grounded directly in official institutional documents.
                    </p>
                    <div className="about-highlights">
                      <div className="about-highlight-item">
                        <span className="about-highlight-icon" aria-hidden="true">📚</span>
                        <span className="about-highlight-text">Courses & Syllabi</span>
                      </div>
                      <div className="about-highlight-item">
                        <span className="about-highlight-icon" aria-hidden="true">📋</span>
                        <span className="about-highlight-text">Registration & Rules</span>
                      </div>
                      <div className="about-highlight-item">
                        <span className="about-highlight-icon" aria-hidden="true">🏛️</span>
                        <span className="about-highlight-text">Clubs & Campus Life</span>
                      </div>
                      <div className="about-highlight-item">
                        <span className="about-highlight-icon" aria-hidden="true">🎯</span>
                        <span className="about-highlight-text">Grounded Answers</span>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="message-list">
                  {messages.map((m, idx) => (
                    <ChatMessage
                      key={m.id}
                      message={m}
                      isLastAssistant={m.role === "assistant" && idx === messages.length - 1}
                      onQuickReply={handleSubmit}
                      onRetry={handleSubmit}
                    />
                  ))}
                </div>
              )}
            </main>

            <footer className="input-area">
              <ChatInput
                onSubmit={handleSubmit}
                onStop={handleStop}
                disabled={isCurrentStreaming}
                isStreaming={isCurrentStreaming}
              />
            </footer>
          </>
        )}
      </div>

      {/* Login Modal */}
      <LoginModal
        isOpen={isLoginOpen}
        onClose={() => setIsLoginOpen(false)}
        onLoginSuccess={handleLoginSuccess}
      />

      {/* User Management Modal (Admin Only) */}
      {isAdmin && (
        <UserManagementModal
          isOpen={isUserMgmtOpen}
          onClose={() => setIsUserMgmtOpen(false)}
          currentUser={currentUser}
        />
      )}
    </div>
  );
}
