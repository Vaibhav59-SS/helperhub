/**
 * HelperHub - Real-time React Chat Component
 * Enables instantaneous messaging & background synchronization between users without page reloads.
 */
(function () {
  "use strict";

  const rootEl = document.getElementById("react-chat-root");
  if (!rootEl || !window.React || !window.ReactDOM) {
    return;
  }

  const { useState, useEffect, useRef } = React;
  const e = React.createElement;

  // Web Audio API notification chime (no external MP3/audio files needed)
  function playNotificationChime() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
      osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.12); // A5

      gain.gain.setValueAtTime(0.12, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch (err) {
      // Browsers may block audio autoplay before first user interaction
    }
  }

  // Format timestamp (e.g. "14:30 • 2026-11-07")
  function formatTime(createdAt) {
    if (!createdAt) return "";
    const s = String(createdAt).replace("T", " ");
    if (s.length >= 16) {
      const time = s.substring(11, 16);
      const date = s.substring(0, 10);
      return `${time} • ${date}`;
    }
    return s;
  }

  function RealtimeChatApp(props) {
    const { currentUserId, currentUserName, otherId, otherName, otherRole, csrfToken } = props;

    // Read initial messages from DOM script tag
    const getInitialMessages = () => {
      try {
        const dataScript = document.getElementById("initial-messages-data");
        if (dataScript && dataScript.textContent) {
          const parsed = JSON.parse(dataScript.textContent);
          if (Array.isArray(parsed)) return parsed;
        }
      } catch (err) {
        console.error("Failed to parse initial messages:", err);
      }
      return [];
    };

    const [messages, setMessages] = useState(getInitialMessages);
    const [inputText, setInputText] = useState("");
    const [salaryProposal, setSalaryProposal] = useState("");
    const [showSalary, setShowSalary] = useState(false);
    const [isSending, setIsSending] = useState(false);
    const [syncState, setSyncState] = useState("connected"); // connected, syncing, error
    const [lastSyncTime, setLastSyncTime] = useState("Just now");
    const [soundEnabled, setSoundEnabled] = useState(() => {
      return localStorage.getItem("helperhub_chat_sound") !== "disabled";
    });
    const [hasUnseenBelow, setHasUnseenBelow] = useState(false);

    const messagesEndRef = useRef(null);
    const chatContainerRef = useRef(null);
    const textareaRef = useRef(null);
    const lastMsgCountRef = useRef(messages.length);
    const originalTitleRef = useRef(document.title);
    const titleFlashTimerRef = useRef(null);

    const isUserNearBottom = () => {
      const el = chatContainerRef.current;
      if (!el) return true;
      const threshold = 120;
      return el.scrollHeight - el.scrollTop - el.clientHeight < threshold;
    };

    const scrollToBottom = (smooth = true) => {
      if (messagesEndRef.current) {
        messagesEndRef.current.scrollIntoView({
          behavior: smooth ? "smooth" : "auto",
          block: "end",
        });
      }
      setHasUnseenBelow(false);
    };

    // Flash browser tab title when a new message arrives from counterpart
    const flashTabTitle = (senderName) => {
      if (document.hasFocus()) return;
      if (titleFlashTimerRef.current) clearInterval(titleFlashTimerRef.current);

      let isAlt = false;
      titleFlashTimerRef.current = setInterval(() => {
        document.title = isAlt ? `(1) New message from ${senderName}` : originalTitleRef.current;
        isAlt = !isAlt;
      }, 1000);

      const clearTitleFlash = () => {
        if (titleFlashTimerRef.current) {
          clearInterval(titleFlashTimerRef.current);
          titleFlashTimerRef.current = null;
        }
        document.title = originalTitleRef.current;
        window.removeEventListener("focus", clearTitleFlash);
      };
      window.addEventListener("focus", clearTitleFlash);
    };

    // Scroll to bottom on initial mount
    useEffect(() => {
      scrollToBottom(false);
      lastMsgCountRef.current = messages.length;
    }, []);

    // Polling effect: fetch messages every 2.5 seconds
    useEffect(() => {
      let isMounted = true;

      const fetchMessages = async () => {
        try {
          const res = await fetch(`/api/messages?other_id=${encodeURIComponent(otherId)}&t=${Date.now()}`, {
            headers: { "Cache-Control": "no-cache" }
          });
          if (!res.ok) throw new Error("HTTP " + res.status);
          const data = await res.json();
          if (!isMounted || !Array.isArray(data.messages)) return;

          const newMsgs = data.messages;
          const prevCount = lastMsgCountRef.current;

          // Check if there are newly arrived messages
          if (newMsgs.length > prevCount) {
            const incoming = newMsgs.slice(prevCount);
            const hasFromOther = incoming.some(
              (m) => String(m.sender_id) === String(otherId)
            );

            if (hasFromOther) {
              if (soundEnabled) {
                playNotificationChime();
              }
              flashTabTitle(otherName);
            }

            setMessages(newMsgs);
            lastMsgCountRef.current = newMsgs.length;

            if (isUserNearBottom()) {
              setTimeout(() => scrollToBottom(true), 50);
            } else {
              setHasUnseenBelow(true);
            }
          } else if (newMsgs.length !== messages.length) {
            setMessages(newMsgs);
            lastMsgCountRef.current = newMsgs.length;
          }

          setSyncState("connected");
          const now = new Date();
          setLastSyncTime(
            now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
          );
        } catch (err) {
          if (isMounted) setSyncState("error");
        }
      };

      const intervalId = setInterval(fetchMessages, 2500);

      return () => {
        isMounted = false;
        clearInterval(intervalId);
      };
    }, [otherId, soundEnabled, otherName, messages.length]);

    // Handle sending a message
    const handleSendMessage = async (ev) => {
      if (ev) ev.preventDefault();
      const trimmedBody = inputText.trim();
      if (!trimmedBody || isSending) return;

      setIsSending(true);
      const tempId = "client-" + Date.now();
      const optimisticMsg = {
        id: tempId,
        sender_id: currentUserId,
        recipient_id: otherId,
        body: trimmedBody,
        salary_proposal: salaryProposal.trim(),
        created_at: new Date().toISOString().replace("T", " ").substring(0, 19),
        sender_name: currentUserName,
        is_read: 0,
        sending: true
      };

      // Immediate optimistic update in UI
      setMessages((prev) => [...prev, optimisticMsg]);
      lastMsgCountRef.current += 1;
      setInputText("");
      setSalaryProposal("");
      setShowSalary(false);
      setTimeout(() => scrollToBottom(true), 30);

      try {
        const response = await fetch("/api/messages", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
          },
          body: JSON.stringify({
            recipient_id: otherId,
            body: trimmedBody,
            salary_proposal: optimisticMsg.salary_proposal
          })
        });

        const data = await response.json();
        if (response.ok && data.success) {
          // Immediately sync with database
          const refreshRes = await fetch(`/api/messages?other_id=${encodeURIComponent(otherId)}&t=${Date.now()}`);
          if (refreshRes.ok) {
            const refreshData = await refreshRes.json();
            if (Array.isArray(refreshData.messages)) {
              setMessages(refreshData.messages);
              lastMsgCountRef.current = refreshData.messages.length;
            }
          }
        } else {
          alert("Failed to send message: " + (data.error || "Please try again."));
          setMessages((prev) => prev.filter((m) => m.id !== tempId));
          lastMsgCountRef.current -= 1;
          setInputText(trimmedBody);
        }
      } catch (err) {
        console.error("Message send error:", err);
        alert("Network error: Could not send message. Please check connection.");
        setMessages((prev) => prev.filter((m) => m.id !== tempId));
        lastMsgCountRef.current -= 1;
        setInputText(trimmedBody);
      } finally {
        setIsSending(false);
        if (textareaRef.current) {
          textareaRef.current.focus();
        }
      }
    };

    // Press Enter to send, Shift+Enter for newline
    const handleKeyDown = (ev) => {
      if (ev.key === "Enter" && !ev.shiftKey) {
        ev.preventDefault();
        handleSendMessage();
      }
    };

    const toggleSound = () => {
      setSoundEnabled((prev) => {
        const next = !prev;
        localStorage.setItem("helperhub_chat_sound", next ? "enabled" : "disabled");
        if (next) playNotificationChime();
        return next;
      });
    };

    return e(
      "div",
      { className: "chat-container shadow-sm mb-3 position-relative" },
      // Top Real-time Status Toolbar
      e(
        "div",
        { className: "react-chat-toolbar d-flex justify-content-between align-items-center px-3 py-2 bg-light border-bottom small" },
        e(
          "div",
          { className: "d-flex align-items-center gap-2" },
          e("span", {
            className: "live-status-dot",
            style: { backgroundColor: syncState === "connected" ? "#22c55e" : "#f59e0b" }
          }),
          e("span", { className: "fw-semibold text-dark" },
            syncState === "connected" ? "Live React Chat" : "Connecting..."
          ),
          e("span", { className: "text-muted d-none d-sm-inline", style: { fontSize: "0.72rem" } },
            "(Auto-sync active without reload)"
          )
        ),
        e(
          "div",
          { className: "d-flex align-items-center gap-3" },
          e(
            "span",
            { className: "text-muted d-none d-md-inline", style: { fontSize: "0.72rem" } },
            "Synced: ",
            lastSyncTime
          ),
          e(
            "button",
            {
              type: "button",
              className: "btn btn-sm btn-link text-decoration-none text-secondary p-0",
              title: soundEnabled ? "Chime sound enabled on incoming message" : "Chime sound muted",
              onClick: toggleSound
            },
            e("i", { className: `bi ${soundEnabled ? "bi-volume-up-fill text-primary" : "bi-volume-mute-fill text-muted"} me-1` }),
            e("span", { style: { fontSize: "0.75rem" } }, soundEnabled ? "Sound On" : "Muted")
          )
        )
      ),

      // Scrollable Messages Thread
      e(
        "div",
        {
          id: "chat-messages",
          className: "chat-messages",
          ref: chatContainerRef,
          onScroll: () => {
            if (isUserNearBottom()) setHasUnseenBelow(false);
          }
        },
        messages.length === 0
          ? e(
              "div",
              { className: "text-center text-muted my-auto py-5" },
              e("i", { className: "bi bi-chat-quote fs-1 text-secondary d-block mb-2" }),
              e("p", { className: "mb-0 fw-semibold text-dark" }, "No messages exchanged yet."),
              e("span", { className: "small" }, "Type below to start discussing work scope, timings, and salary terms.")
            )
          : messages.map((m) => {
              const isSent = String(m.sender_id) === String(currentUserId);
              return e(
                "div",
                {
                  key: m.id,
                  className: `chat-bubble ${isSent ? "sent" : "received"} ${m.sending ? "chat-bubble-sending" : ""}`
                },
                e("div", { className: "small fw-bold mb-1 opacity-75" }, m.sender_name || (isSent ? "You" : otherName)),
                e("div", { style: { wordBreak: "break-word", whiteSpace: "pre-wrap" } }, m.body),
                m.salary_proposal
                  ? e(
                      "div",
                      { className: "chat-salary-badge" },
                      e("i", { className: "bi bi-currency-rupee me-1" }),
                      "Proposed: ",
                      m.salary_proposal
                    )
                  : null,
                e(
                  "div",
                  { className: "small opacity-75 text-end mt-1", style: { fontSize: "0.7rem" } },
                  m.sending ? "Sending..." : formatTime(m.created_at)
                )
              );
            }),
        e("div", { ref: messagesEndRef })
      ),

      // Floating "New messages below" pill
      hasUnseenBelow &&
        e(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-sm scroll-bottom-pill",
            onClick: () => scrollToBottom(true)
          },
          e("i", { className: "bi bi-arrow-down-circle-fill me-1" }),
          "New message below"
        ),

      // Input Form Area
      e(
        "div",
        { className: "p-3 bg-white border-top" },
        // Salary proposal collapsible row
        showSalary &&
          e(
            "div",
            { className: "mb-2 p-2 bg-light border rounded d-flex align-items-center gap-2" },
            e("span", { className: "small fw-semibold text-secondary text-nowrap" },
              e("i", { className: "bi bi-currency-rupee me-1" }),
              "Attach Compensation:"
            ),
            e("input", {
              type: "text",
              className: "form-control form-control-sm",
              placeholder: "e.g. ₹20,000 / month or ₹250 / hr",
              value: salaryProposal,
              onChange: (ev) => setSalaryProposal(ev.target.value)
            }),
            e(
              "button",
              {
                type: "button",
                className: "btn btn-sm btn-outline-secondary text-nowrap",
                onClick: () => {
                  setSalaryProposal("");
                  setShowSalary(false);
                }
              },
              "Remove"
            )
          ),

        // Textarea & Send button
        e(
          "form",
          { onSubmit: handleSendMessage },
          e(
            "div",
            { className: "row g-2 align-items-stretch" },
            e(
              "div",
              { className: "col-md-9" },
              e("textarea", {
                ref: textareaRef,
                className: "form-control",
                rows: 2,
                placeholder: "Type a message... (Press Enter to send, Shift+Enter for new line)",
                value: inputText,
                maxLength: 2000,
                onChange: (ev) => setInputText(ev.target.value),
                onKeyDown: handleKeyDown,
                disabled: isSending
              }),
              e(
                "div",
                { className: "d-flex justify-content-between align-items-center mt-1" },
                e(
                  "button",
                  {
                    type: "button",
                    className: "btn btn-sm btn-link p-0 text-decoration-none small text-secondary",
                    onClick: () => setShowSalary(!showSalary)
                  },
                  e("i", { className: "bi bi-cash-coin me-1 text-warning" }),
                  showSalary ? "Hide salary proposal" : "+ Attach compensation figure"
                ),
                e(
                  "span",
                  { className: "text-muted", style: { fontSize: "0.72rem" } },
                  inputText.length > 0 ? `${inputText.length}/2000` : "Enter to send"
                )
              )
            ),
            e(
              "div",
              { className: "col-md-3 d-flex flex-column" },
              e(
                "button",
                {
                  type: "submit",
                  className: "btn btn-primary-custom w-100 flex-grow-1 py-2 d-flex align-items-center justify-content-center gap-2",
                  disabled: !inputText.trim() || isSending
                },
                isSending
                  ? [e("span", { key: "spin", className: "spinner-border spinner-border-sm" }), "Sending..."]
                  : [e("i", { key: "icon", className: "bi bi-send-fill" }), "Send"]
              )
            )
          )
        )
      )
    );
  }

  // Read root attributes
  const currentUserId = rootEl.getAttribute("data-current-user-id");
  const currentUserName = rootEl.getAttribute("data-current-user-name") || "User";
  const otherId = rootEl.getAttribute("data-other-id");
  const otherName = rootEl.getAttribute("data-other-name") || "Other";
  const otherRole = rootEl.getAttribute("data-other-role") || "user";
  const csrfToken = rootEl.getAttribute("data-csrf-token") || "";

  const rootProps = {
    currentUserId,
    currentUserName,
    otherId,
    otherName,
    otherRole,
    csrfToken
  };

  if (ReactDOM.createRoot) {
    const root = ReactDOM.createRoot(rootEl);
    root.render(e(RealtimeChatApp, rootProps));
  } else if (ReactDOM.render) {
    ReactDOM.render(e(RealtimeChatApp, rootProps), rootEl);
  }
})();
