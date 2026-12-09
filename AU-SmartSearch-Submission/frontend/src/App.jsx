
import { useState, useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";
import "./App.css";

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [loading, setLoading] = useState(false);

  const [conversations, setConversations] = useState([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [deletingSessionId, setDeletingSessionId] = useState(null);
  const [searchTerm, setSearchTerm] = useState("");

  // ============================================================
  // LOAD SAVED CONVERSATIONS
  // ============================================================

  const loadConversations = useCallback(async () => {
    setHistoryLoading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/conversations"
      );

      if (!response.ok) {
        throw new Error("Unable to load chat history.");
      }

      const data = await response.json();

      setConversations(data.conversations || []);

    } catch (error) {
      console.error("Chat history error:", error);

    } finally {
      setHistoryLoading(false);
    }
  }, []);

  // Load conversations when application starts.

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // ============================================================
  // START NEW CHAT
  // ============================================================

  const startNewChat = () => {
    setMessages([]);
    setQuestion("");
    setSessionId(null);
    setSearchTerm("");
    setHistoryOpen(false);
  };

  // ============================================================
  // OPEN PREVIOUS CONVERSATION WITH SAVED SOURCES
  // ============================================================

  const openConversation = async (selectedSessionId) => {
    setHistoryLoading(true);

    try {
      const response = await fetch(
        `http://127.0.0.1:8000/chat/${selectedSessionId}/history`
      );

      if (!response.ok) {
        throw new Error("Unable to open this conversation.");
      }

      const data = await response.json();

      const savedMessages = data.history.map((message) => ({
        role: message.role,
        content: message.content,
        sources: Array.isArray(message.sources)
          ? message.sources
          : [],
      }));

      setMessages(savedMessages);
      setSessionId(data.session_id);
      setQuestion("");
      setHistoryOpen(false);

    } catch (error) {
      console.error("Open conversation error:", error);
      window.alert(error.message);

    } finally {
      setHistoryLoading(false);
    }
  };

  // ============================================================
  // DELETE INDIVIDUAL CONVERSATION
  // ============================================================

  const deleteConversation = async (targetSessionId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this conversation?"
    );

    if (!confirmed) return;

    setDeletingSessionId(targetSessionId);

    try {
      const response = await fetch(
        `http://127.0.0.1:8000/chat/${targetSessionId}`,
        {
          method: "DELETE",
        }
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));

        throw new Error(
          errorData.detail || "Unable to delete conversation."
        );
      }

      // Remove deleted conversation from sidebar.

      setConversations((prev) =>
        prev.filter(
          (chat) => chat.session_id !== targetSessionId
        )
      );

      // Clear screen if deleted conversation is active.

      if (sessionId === targetSessionId) {
        setMessages([]);
        setQuestion("");
        setSessionId(null);
      }

    } catch (error) {
      console.error("Delete conversation error:", error);
      window.alert(error.message);

    } finally {
      setDeletingSessionId(null);
    }
  };

  // ============================================================
  // SEND MESSAGE
  // ============================================================

  const sendMessage = async () => {
    if (!question.trim() || loading) return;

    const currentQuestion = question.trim();

    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: currentQuestion,
      },
    ]);

    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/chat",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            question: currentQuestion,
            session_id: sessionId,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(
          "Unable to get a response from the server."
        );
      }

      const data = await response.json();

      if (data.session_id) {
        setSessionId(data.session_id);
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          sources: data.sources || [],
        },
      ]);

      // Refresh conversation list after new response.

      await loadConversations();

    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: error.message,
        },
      ]);

    } finally {
      setLoading(false);
    }
  };

  // ============================================================
  // TOGGLE CHAT HISTORY
  // ============================================================

  const toggleHistory = () => {
    const nextState = !historyOpen;

    setHistoryOpen(nextState);

    if (nextState) {
      loadConversations();
    }
  };

  // ============================================================
  // CONVERSATION DATE AND TIME
  // ============================================================

  const getConversationDate = (conversation) => {
    const dateValue =
      conversation.updated_at || conversation.created_at;

    if (!dateValue) return null;

    const date = new Date(dateValue);

    return Number.isNaN(date.getTime()) ? null : date;
  };

  // ============================================================
  // GROUP CONVERSATIONS BY DATE
  // ============================================================

  const getConversationGroup = (conversation) => {
    const date = getConversationDate(conversation);

    if (!date) return "Older";

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    const chatDate = new Date(date);
    chatDate.setHours(0, 0, 0, 0);

    const difference = Math.floor(
      (today.getTime() - chatDate.getTime()) /
      (24 * 60 * 60 * 1000)
    );

    if (difference === 0) {
      return "Today";
    }

    if (difference === 1) {
      return "Yesterday";
    }

    if (difference >= 2 && difference <= 6) {
      return "Previous 7 Days";
    }

    return "Older";
  };

  // ============================================================
  // FORMAT CONVERSATION TIME
  // ============================================================

  const formatConversationTime = (conversation) => {
    const date = getConversationDate(conversation);

    if (!date) return "Date unavailable";

    const isToday =
      getConversationGroup(conversation) === "Today";

    const options = isToday
      ? {
          hour: "2-digit",
          minute: "2-digit",
          hour12: true,
        }
      : {
          day: "2-digit",
          month: "short",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
          hour12: true,
        };

    return new Intl.DateTimeFormat(
      "en-IN",
      options
    ).format(date);
  };

  // ============================================================
  // SEARCH CONVERSATIONS
  // ============================================================

  const filteredConversations = conversations.filter(
    (conversation) =>
      (conversation.title || "New Chat")
        .toLowerCase()
        .includes(searchTerm.trim().toLowerCase())
  );

  // ============================================================
  // CREATE DATE-WISE CONVERSATION GROUPS
  // ============================================================

  const groupOrder = [
    "Today",
    "Yesterday",
    "Previous 7 Days",
    "Older",
  ];

  const conversationGroups = groupOrder
    .map((groupName) => ({
      title: groupName,
      items: filteredConversations.filter(
        (conversation) =>
          getConversationGroup(conversation) === groupName
      ),
    }))
    .filter((group) => group.items.length > 0);

  // ============================================================
  // MAIN UI
  // ============================================================

  return (
    <div className="app">

      {/* HEADER */}

      <header className="header">

        <div className="logo">AU</div>

        <div>
          <h2>AU SmartSearch</h2>
          <p>AI Banking Assistant</p>
        </div>

        <div className="header-actions">

          <button
            className="history-button"
            onClick={toggleHistory}
            disabled={historyLoading}
            aria-expanded={historyOpen}
          >
            Chat History
          </button>

          <button
            className="new-chat-button"
            onClick={startNewChat}
            disabled={loading}
          >
            + New Chat
          </button>

          <span className="status">● Online</span>

        </div>

      </header>

      {/* BACKGROUND OVERLAY */}

      <button
        type="button"
        aria-label="Close chat history"
        className={`history-overlay ${
          historyOpen ? "visible" : ""
        }`}
        onClick={() => setHistoryOpen(false)}
        tabIndex={historyOpen ? 0 : -1}
      />

      {/* ANIMATED CHAT HISTORY SIDEBAR */}

      <aside
        className={`history-sidebar ${
          historyOpen ? "open" : ""
        }`}
        aria-hidden={!historyOpen}
      >

        {/* HISTORY HEADER */}

        <div className="history-header">

          <h3>Chat History</h3>

          <button
            type="button"
            aria-label="Close chat history"
            className="history-close-button"
            onClick={() => setHistoryOpen(false)}
            tabIndex={historyOpen ? 0 : -1}
          >
            ✕
          </button>

        </div>

        {/* SEARCH BAR */}

        <div className="history-search-wrapper">

          <span
            className="history-search-icon"
            aria-hidden="true"
          >
            ⌕
          </span>

          <input
            type="search"
            className="history-search"
            placeholder="Search conversations..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            aria-label="Search conversations by title"
          />

          {searchTerm && (
            <button
              type="button"
              className="history-search-clear"
              onClick={() => setSearchTerm("")}
              aria-label="Clear search"
            >
              ✕
            </button>
          )}

        </div>

        {/* HISTORY CONTENT */}

        {historyLoading ? (

          <p className="history-message">
            Loading conversations...
          </p>

        ) : conversations.length === 0 ? (

          <p className="history-message">
            No saved conversations yet.
          </p>

        ) : filteredConversations.length === 0 ? (

          <p className="history-message">
            No conversations found for "{searchTerm}".
          </p>

        ) : (

          <div className="history-groups">

            {conversationGroups.map((group) => (

              <section
                className="history-group"
                key={group.title}
              >

                {/* DATE GROUP HEADING */}

                <h4 className="history-group-title">
                  {group.title}
                </h4>

                <div className="history-list">

                  {group.items.map((conversation) => (

                    <div
                      className={`history-item-row ${
                        sessionId === conversation.session_id
                          ? "active"
                          : ""
                      }`}
                      key={conversation.session_id}
                    >

                      {/* OPEN CONVERSATION */}

                      <button
                        type="button"
                        className="history-item"
                        onClick={() =>
                          openConversation(conversation.session_id)
                        }
                        disabled={
                          historyLoading ||
                          deletingSessionId !== null
                        }
                      >

                        <strong>
                          {conversation.title || "New Chat"}
                        </strong>

                        <small>
                          {conversation.total_messages} messages
                        </small>

                        <small className="history-time">
                          {formatConversationTime(conversation)}
                        </small>

                      </button>

                      {/* DELETE CONVERSATION */}

                      <button
                        type="button"
                        className="history-delete-button"
                        title="Delete conversation"
                        aria-label={`Delete ${conversation.title}`}
                        onClick={() =>
                          deleteConversation(conversation.session_id)
                        }
                        disabled={deletingSessionId !== null}
                      >
                        {deletingSessionId === conversation.session_id
                          ? "..."
                          : "Delete"}
                      </button>

                    </div>

                  ))}

                </div>

              </section>

            ))}

          </div>

        )}

      </aside>

      {/* MAIN CHAT CONTAINER */}

      <main className="chat-container">

        {/* WELCOME SCREEN */}

        <div className="welcome">

          <h1>How can I help you today?</h1>

          <p>
            Ask me anything about AU Small Finance Bank products.
          </p>

          {messages.length === 0 && (

            <div className="suggested-questions">

              <h3>Suggested Questions</h3>

              <button
                type="button"
                onClick={() =>
                  setQuestion(
                    "What is the AMB for AU Royale Savings Account?"
                  )
                }
              >
                What is the AMB for AU Royale Savings Account?
              </button>

              <button
                type="button"
                onClick={() =>
                  setQuestion(
                    "What are the benefits of AU Digital Savings Account?"
                  )
                }
              >
                What are the benefits of AU Digital Savings Account?
              </button>

              <button
                type="button"
                onClick={() =>
                  setQuestion(
                    "Which savings accounts have no minimum balance?"
                  )
                }
              >
                Which savings accounts have no minimum balance?
              </button>

              <button
                type="button"
                onClick={() =>
                  setQuestion(
                    "Which AU banking products offer airport lounge access?"
                  )
                }
              >
                Which products offer airport lounge access?
              </button>

            </div>

          )}

        </div>

        {/* MESSAGES */}

        <div className="messages">

          {messages.map((message, index) => (

            <div
              key={index}
              className={`message ${message.role}`}
            >

              <strong>
                {message.role === "user"
                  ? "You"
                  : "AU Assistant"}
              </strong>

              {/* MARKDOWN RENDERING */}

              {message.role === "assistant" ? (

                <div className="markdown-content">

                  <ReactMarkdown>
                    {message.content}
                  </ReactMarkdown>

                </div>

              ) : (

                <p>{message.content}</p>

              )}

              {/* EXPANDABLE SOURCES */}

              {message.role === "assistant" &&
                message.sources?.length > 0 && (

                  <div className="sources">

                    <strong>
                      Sources ({message.sources.length}):
                    </strong>

                    {message.sources.map((source, sourceIndex) => (

                      <details
                        className="source-item"
                        key={sourceIndex}
                      >

                        <summary>
                          {source.heading ||
                            source.section ||
                            "Bank Knowledge Base"}
                        </summary>

                        <div className="source-content">

                          <p>
                            {source.content ||
                              "No supporting text available."}
                          </p>

                          <small>
                            Section: {source.section || "General"}
                          </small>

                        </div>

                      </details>

                    ))}

                  </div>

                )}

            </div>

          ))}

          {loading && (
            <div className="loading">
              Thinking...
            </div>
          )}

        </div>

        {/* INPUT AREA */}

        <div className="input-area">

          <textarea
            value={question}
            onChange={(e) =>
              setQuestion(e.target.value)
            }
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey
              ) {
                e.preventDefault();
                sendMessage();
              }
            }}
            placeholder="Ask about savings accounts, FD, loans..."
          />

          <button
            onClick={sendMessage}
            disabled={loading || !question.trim()}
          >
            Send
          </button>

        </div>

        {/* DISCLAIMER */}

        <p className="disclaimer">
          Information is based on the available bank knowledge base.
        </p>

      </main>

    </div>
  );
}

export default App;
