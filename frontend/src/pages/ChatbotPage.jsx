import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Database,
  ExternalLink,
  History,
  Lock,
  MessageSquarePlus,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import {
  clearSessionMessages,
  createChatSession,
  deleteChatSession,
  fetchChatbotStatus,
  fetchSessionMessages,
  listChatSessions,
  sendChatMessage,
} from "../api/chatbotService";
import { extractApiError } from "../api/client";
import ConfirmDialog from "../components/common/ConfirmDialog";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";

function renderFormattedText(text) {
  if (!text) return null;
  const lines = text.split("\n");
  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-slate-700">
      {lines.map((rawLine, idx) => {
        const line = rawLine.trim();
        if (!line) return <div key={idx} className="h-1" />;

        // Bold heading line like **Title**
        if (line.startsWith("**") && line.endsWith("**") && line.length > 4) {
          return (
            <p key={idx} className="font-semibold text-slate-900 pt-1">
              {line.slice(2, -2)}
            </p>
          );
        }

        // Bullet line
        const isBullet = line.startsWith("- ") || line.startsWith("• ");
        const display = isBullet ? line.slice(2) : line;

        // Parse simple inline **bold** and `code` tokens cleanly
        const parts = display.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
        const rendered = parts.map((part, pIdx) => {
          if (part.startsWith("**") && part.endsWith("**")) {
            return (
              <strong key={pIdx} className="font-semibold text-slate-900">
                {part.slice(2, -2)}
              </strong>
            );
          }
          if (part.startsWith("`") && part.endsWith("`")) {
            return (
              <code
                key={pIdx}
                className="px-1.5 py-0.5 rounded bg-slate-100 text-emerald-900 text-xs font-mono"
              >
                {part.slice(1, -1)}
              </code>
            );
          }
          return part;
        });

        if (isBullet) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-2 w-1.5 h-1.5 rounded-full bg-emerald-700 shrink-0" />
              <div>{rendered}</div>
            </div>
          );
        }
        return <p key={idx}>{rendered}</p>;
      })}
    </div>
  );
}

export default function ChatbotPage() {
  const [statusInfo, setStatusInfo] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState("");
  const [bootLoading, setBootLoading] = useState(true);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [lastFailedPrompt, setLastFailedPrompt] = useState("");
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const [deleteTargetId, setDeleteTargetId] = useState(null);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, sending]);

  const loadSessions = useCallback(async () => {
    const list = await listChatSessions();
    setSessions(list);
    return list;
  }, []);

  const selectSession = useCallback(async (sessionId) => {
    setActiveSessionId(sessionId);
    setError("");
    setMessagesLoading(true);
    try {
      const msgs = await fetchSessionMessages(sessionId);
      setMessages(msgs);
    } catch (err) {
      setError(extractApiError(err, "Failed to load conversation history."));
    } finally {
      setMessagesLoading(false);
      setMobileHistoryOpen(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    (async () => {
      setBootLoading(true);
      setError("");
      try {
        const [st, sessList] = await Promise.all([fetchChatbotStatus(), listChatSessions()]);
        if (!mounted) return;
        setStatusInfo(st);
        setSessions(sessList);
        if (sessList.length > 0) {
          const firstId = sessList[0].id;
          setActiveSessionId(firstId);
          const msgs = await fetchSessionMessages(firstId);
          if (mounted) setMessages(msgs);
        }
      } catch (err) {
        if (mounted) {
          setError(extractApiError(err, "Unable to initialize AI Farming Assistant."));
        }
      } finally {
        if (mounted) setBootLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  const handleNewChat = async () => {
    setError("");
    try {
      const created = await createChatSession("Farming Assistant Chat");
      setSessions((prev) => [created, ...prev]);
      setActiveSessionId(created.id);
      setMessages([]);
      setMobileHistoryOpen(false);
    } catch (err) {
      setError(extractApiError(err, "Could not create a new chat session."));
    }
  };

  const handleClearChat = async () => {
    setConfirmClearOpen(false);
    if (!activeSessionId) {
      setMessages([]);
      return;
    }
    try {
      await clearSessionMessages(activeSessionId);
      setMessages([]);
      await loadSessions();
    } catch (err) {
      setError(extractApiError(err, "Failed to clear chat messages."));
    }
  };

  const handleDeleteSession = async () => {
    if (!deleteTargetId) return;
    const target = deleteTargetId;
    setDeleteTargetId(null);
    try {
      await deleteChatSession(target);
      const updated = await loadSessions();
      if (activeSessionId === target) {
        if (updated.length > 0) {
          await selectSession(updated[0].id);
        } else {
          setActiveSessionId(null);
          setMessages([]);
        }
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to delete conversation."));
    }
  };

  const submitPrompt = async (promptText) => {
    const clean = promptText.trim();
    if (!clean || sending) return;

    setError("");
    setLastFailedPrompt("");
    setSending(true);
    setInputText("");

    // Optimistic pending user bubble while waiting
    const tempId = `temp-${Date.now()}`;
    const optimisticUser = {
      id: tempId,
      role: "user",
      content: clean,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await sendChatMessage({
        message: clean,
        session_id: activeSessionId || undefined,
      });
      setActiveSessionId(res.session_id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempId),
        res.user_message,
        res.assistant_message,
      ]);
      await loadSessions();
    } catch (err) {
      // Remove failed optimistic user bubble and let user retry effortlessly
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setInputText(clean);
      setLastFailedPrompt(clean);
      setError(
        extractApiError(
          err,
          "AI Farming Assistant could not process your request. Please check backend/AI configuration and try again."
        )
      );
    } finally {
      setSending(false);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    submitPrompt(inputText);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitPrompt(inputText);
    }
  };

  const providerLabel =
    statusInfo?.active_provider === "grounded_rag"
      ? "Grounded Swine RAG + Live Farm DB"
      : `${(statusInfo?.active_provider || "AI").toUpperCase()} (${statusInfo?.model_name || ""})`;

  return (
    <AppLayout pageTitle="AI Farming Assistant">
      <div className="flex flex-col lg:flex-row gap-4 h-[calc(100vh-8.5rem)] min-h-[540px]">
        {/* Left Sidebar: Sessions & Role Scope (Desktop + Mobile Slide-over) */}
        <aside
          className={`${
            mobileHistoryOpen
              ? "fixed inset-0 z-40 bg-slate-900/50 lg:static lg:bg-transparent"
              : "hidden lg:flex"
          } lg:w-72 shrink-0 flex-col`}
        >
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm flex flex-col h-full w-80 lg:w-full max-w-full overflow-hidden">
            <div className="p-3.5 border-b border-slate-200 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <History className="w-4 h-4 text-emerald-800" />
                <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                  Conversations
                </h2>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900"
                >
                  <MessageSquarePlus className="w-3.5 h-3.5" />
                  New Chat
                </button>
                <button
                  type="button"
                  onClick={() => setMobileHistoryOpen(false)}
                  className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
                  aria-label="Close chat history"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5">
              {sessions.length === 0 ? (
                <div className="text-center py-8 px-3">
                  <Bot className="w-7 h-7 text-slate-300 mx-auto mb-2" />
                  <p className="text-xs text-slate-500">
                    No saved chats yet. Ask a farming or herd question to begin.
                  </p>
                </div>
              ) : (
                sessions.map((sess) => {
                  const isActive = sess.id === activeSessionId;
                  return (
                    <div
                      key={sess.id}
                      className={`group flex items-start justify-between gap-2 p-2.5 rounded-lg border transition-colors cursor-pointer ${
                        isActive
                          ? "bg-emerald-50 border-emerald-300 text-emerald-950"
                          : "bg-white border-transparent hover:bg-slate-50 hover:border-slate-200 text-slate-700"
                      }`}
                      onClick={() => selectSession(sess.id)}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-semibold truncate">{sess.title}</p>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {sess.message_count} messages ·{" "}
                          {new Date(sess.created_at).toLocaleDateString()}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setDeleteTargetId(sess.id);
                        }}
                        className="p-1 rounded text-slate-400 hover:text-rose-600 hover:bg-rose-50 opacity-80 group-hover:opacity-100"
                        aria-label={`Delete conversation ${sess.title}`}
                        title="Delete conversation"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>

            {statusInfo && (
              <div className="p-3 border-t border-slate-200 bg-slate-50 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-slate-700 flex items-center gap-1">
                    <Lock className="w-3 h-3 text-emerald-800" />
                    DB Access Scope ({statusInfo.user_role})
                  </span>
                </div>
                <div className="text-[11px] text-slate-600 space-y-1 max-h-32 overflow-y-auto">
                  <p className="text-emerald-800 font-medium">
                    Allowed: {statusInfo.role_capabilities?.allowed?.length || 0} modules
                  </p>
                  {statusInfo.role_capabilities?.restricted?.length > 0 && (
                    <p className="text-amber-700">
                      Restricted: {statusInfo.role_capabilities.restricted[0]}
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        </aside>

        {/* Main Chat Area */}
        <section className="flex-1 bg-white border border-slate-200 rounded-xl shadow-sm flex flex-col min-w-0 overflow-hidden">
          {/* Chat Header */}
          <div className="px-4 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 bg-slate-50/70">
            <div className="flex items-center gap-2.5 min-w-0">
              <button
                type="button"
                onClick={() => setMobileHistoryOpen(true)}
                className="lg:hidden p-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                aria-label="Open chat history"
              >
                <History className="w-4 h-4" />
              </button>
              <div className="w-8 h-8 rounded-lg bg-emerald-800 text-white flex items-center justify-center shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-sm font-semibold text-slate-900">
                    PigFarm AI Farming Assistant
                  </h2>
                  {statusInfo && (
                    <StatusBadge label={providerLabel} variant="success" />
                  )}
                </div>
                <p className="text-[11px] text-slate-500 truncate">
                  {statusInfo
                    ? `${statusInfo.knowledge_documents_count} verified swine guides (${statusInfo.knowledge_chunks_count} indexed sections) + live authorized DB queries`
                    : "Verified swine husbandry RAG + role-scoped live database assistant"}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setConfirmClearOpen(true)}
                disabled={messages.length === 0 || sending}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear Chat
              </button>
            </div>
          </div>

          {/* Veterinary Non-Diagnostic Notice Strip */}
          <div className="px-4 py-2 bg-amber-50 border-b border-amber-200/80 flex items-center gap-2 text-[11px] text-amber-900">
            <ShieldAlert className="w-3.5 h-3.5 text-amber-700 shrink-0" />
            <span>
              <strong>Decision Support Only:</strong> Does not diagnose swine diseases or prescribe drug dosages. Live database facts are strictly separated from general farming guidelines.
            </span>
          </div>

          {/* Messages Viewport */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50/40">
            {bootLoading || messagesLoading ? (
              <div className="py-12">
                <LoadingSpinner label="Loading Farming Assistant..." />
              </div>
            ) : messages.length === 0 ? (
              <div className="max-w-2xl mx-auto py-6 space-y-5">
                <div className="text-center space-y-2">
                  <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-800 flex items-center justify-center mx-auto">
                    <Sparkles className="w-6 h-6" />
                  </div>
                  <h3 className="text-base font-semibold text-slate-900">
                    Ask About Swine Husbandry, Biosecurity, or Your Farm Records
                  </h3>
                  <p className="text-xs text-slate-500 max-w-lg mx-auto">
                    Questions are answered using verified veterinary/agricultural guides and live SK Swine Farm records permitted for your role.
                  </p>
                </div>

                {statusInfo?.suggested_prompts?.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {statusInfo.suggested_prompts.map((item, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => submitPrompt(item.prompt)}
                        className="text-left p-3 rounded-xl border border-slate-200 bg-white hover:border-emerald-400 hover:bg-emerald-50/40 transition-colors"
                      >
                        <span className="text-[10px] font-semibold uppercase tracking-wide text-emerald-800">
                          {item.category}
                        </span>
                        <p className="text-xs font-semibold text-slate-900 mt-0.5">
                          {item.label}
                        </p>
                        <p className="text-[11px] text-slate-500 line-clamp-2 mt-0.5">
                          {item.prompt}
                        </p>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === "user";
                if (isUser) {
                  return (
                    <div key={msg.id} className="flex justify-end items-start gap-2.5">
                      <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-emerald-800 text-white px-4 py-2.5 shadow-sm">
                        <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                        <p className="text-[10px] text-emerald-200/80 mt-1 text-right">
                          {new Date(msg.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </p>
                      </div>
                      <div className="w-7 h-7 rounded-full bg-emerald-100 text-emerald-900 flex items-center justify-center shrink-0 mt-0.5">
                        <User className="w-4 h-4" />
                      </div>
                    </div>
                  );
                }

                const hasStructured =
                  msg.farm_data_section ||
                  msg.general_guidance_section ||
                  msg.safety_notice ||
                  (msg.access_warnings && msg.access_warnings.length > 0);

                return (
                  <div key={msg.id} className="flex items-start gap-2.5">
                    <div className="w-7 h-7 rounded-full bg-emerald-800 text-white flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-4 h-4" />
                    </div>
                    <div className="max-w-3xl flex-1 space-y-2.5">
                      {/* Access Denial / RBAC Warnings */}
                      {msg.access_warnings && msg.access_warnings.length > 0 && (
                        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-900 flex items-start gap-2">
                          <Lock className="w-4 h-4 text-rose-700 shrink-0 mt-0.5" />
                          <div className="space-y-1">
                            <p className="font-semibold">Role Permission Notice</p>
                            {msg.access_warnings.map((w, i) => (
                              <p key={i}>{w}</p>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Live Farm Database Section */}
                      {msg.farm_data_section && (
                        <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 shadow-sm">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-900 mb-2">
                            <Database className="w-3.5 h-3.5 text-emerald-800" />
                            Live Farm Database Facts (Authorized for Your Role)
                          </div>
                          {renderFormattedText(msg.farm_data_section)}
                        </div>
                      )}

                      {/* General Farming Guidance Section */}
                      <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm space-y-2">
                        {msg.farm_data_section && (
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 pb-1 border-b border-slate-100">
                            <BookOpen className="w-3.5 h-3.5 text-emerald-700" />
                            General Swine Farming Guidance
                          </div>
                        )}
                        {hasStructured
                          ? msg.general_guidance_section &&
                            renderFormattedText(msg.general_guidance_section)
                          : renderFormattedText(msg.content)}

                        {/* Safety / Veterinary Warning */}
                        {msg.safety_notice && (
                          <div className="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 flex items-start gap-2">
                            <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
                            <span>{msg.safety_notice}</span>
                          </div>
                        )}

                        {/* Sources & Citations */}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center gap-1.5">
                            <span className="text-[11px] font-medium text-slate-500 mr-1">
                              Sources:
                            </span>
                            {msg.citations.map((cite, idx) =>
                              cite.url ? (
                                <a
                                  key={idx}
                                  href={cite.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-slate-100 hover:bg-emerald-50 border border-slate-200 text-[11px] text-slate-700 hover:text-emerald-900"
                                >
                                  <span>
                                    {cite.title} ({cite.organization})
                                  </span>
                                  <ExternalLink className="w-2.5 h-2.5" />
                                </a>
                              ) : (
                                <span
                                  key={idx}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-900"
                                >
                                  <Database className="w-2.5 h-2.5" />
                                  {cite.title}
                                </span>
                              )
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {/* Typing / Loading Indicator */}
            {sending && (
              <div className="flex items-start gap-2.5" aria-live="polite">
                <div className="w-7 h-7 rounded-full bg-emerald-800 text-white flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
                <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm flex items-center gap-2.5">
                  <span className="flex gap-1">
                    <span className="w-2 h-2 rounded-full bg-emerald-700 animate-bounce" />
                    <span className="w-2 h-2 rounded-full bg-emerald-700 animate-bounce [animation-delay:150ms]" />
                    <span className="w-2 h-2 rounded-full bg-emerald-700 animate-bounce [animation-delay:300ms]" />
                  </span>
                  <span className="text-xs text-slate-500">
                    Retrieving farming references & authorized farm records...
                  </span>
                </div>
              </div>
            )}

            {error && (
              <ErrorMessage
                message={error}
                onRetry={lastFailedPrompt ? () => submitPrompt(lastFailedPrompt) : undefined}
              />
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Quick Suggested Bar (when chat has messages) */}
          {messages.length > 0 && statusInfo?.suggested_prompts?.length > 0 && (
            <div className="px-4 py-2 border-t border-slate-100 bg-white flex items-center gap-1.5 overflow-x-auto">
              <span className="text-[11px] text-slate-400 shrink-0 mr-1">Quick ask:</span>
              {statusInfo.suggested_prompts.slice(0, 4).map((item, idx) => (
                <button
                  key={idx}
                  type="button"
                  disabled={sending}
                  onClick={() => submitPrompt(item.prompt)}
                  className="shrink-0 px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 hover:bg-emerald-50 hover:border-emerald-300 text-[11px] text-slate-700 disabled:opacity-50"
                >
                  {item.label}
                </button>
              ))}
            </div>
          )}

          {/* Input Composer */}
          <form
            onSubmit={handleFormSubmit}
            className="p-3 sm:p-4 border-t border-slate-200 bg-white flex items-end gap-2.5"
          >
            <div className="flex-1">
              <label htmlFor="chatbot-input" className="sr-only">
                Ask the PigFarm AI Assistant
              </label>
              <textarea
                id="chatbot-input"
                rows={2}
                maxLength={2000}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={sending || bootLoading}
                placeholder="Ask about pig breeding, farrowing, vaccinations, biosecurity, nutrition, or farm records..."
                className="w-full resize-none rounded-xl border border-slate-300 px-3.5 py-2 text-sm leading-snug text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700 focus:border-emerald-700 disabled:bg-slate-50"
              />
            </div>
            <button
              type="submit"
              disabled={!inputText.trim() || sending || bootLoading}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-emerald-800 text-white text-sm font-medium hover:bg-emerald-900 disabled:opacity-50 shrink-0"
            >
              <Send className="w-4 h-4" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </section>
      </div>

      <ConfirmDialog
        open={confirmClearOpen}
        title="Clear Conversation Messages?"
        message="This will remove all messages inside the current chat session while keeping the session in your history."
        confirmLabel="Clear Messages"
        onConfirm={handleClearChat}
        onCancel={() => setConfirmClearOpen(false)}
      />

      <ConfirmDialog
        open={Boolean(deleteTargetId)}
        title="Delete Chat Session?"
        message="This permanently removes this conversation thread and all of its messages."
        confirmLabel="Delete Session"
        onConfirm={handleDeleteSession}
        onCancel={() => setDeleteTargetId(null)}
      />
    </AppLayout>
  );
}
