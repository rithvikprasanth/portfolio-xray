"use client";

/**
 * The "Ask AI" tab: a chat with the AI explainer, grounded in the current results.
 * The conversation lives in this component's state (it isn't stored anywhere).
 */

import { useEffect, useRef, useState } from "react";
import { fetchChatStatus, MAX_QUESTION_CHARS, streamChat, type ChatMessage } from "@/lib/chat";
import { Card, Notice } from "./ui";

const STARTER_QUESTIONS = [
  "Which two of my funds overlap the most, and why does that matter?",
  "Why is my Sharpe ratio low or high compared with the others?",
  "Explain maximum drawdown using my numbers.",
  "What does the efficient frontier in the optimiser chart show?",
];

type ChatTabProps = {
  context: Record<string, unknown> | null;
  messages: ChatMessage[];
  setMessages: (update: (current: ChatMessage[]) => ChatMessage[]) => void;
};

export default function ChatTab({ context, messages, setMessages }: ChatTabProps) {
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchChatStatus().then(setConfigured);
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages]);

  async function send(question: string) {
    const text = question.trim();
    if (!text || isSending) return;
    setError(null);
    setDraft("");
    setIsSending(true);

    const conversation: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(() => [...conversation, { role: "assistant", content: "" }]);

    try {
      await streamChat(conversation, context, (piece) =>
        setMessages((current) => {
          const updated = [...current];
          const last = updated[updated.length - 1];
          updated[updated.length - 1] = { ...last, content: last.content + piece };
          return updated;
        }),
      );
    } catch (sendError) {
      setError(sendError instanceof Error ? sendError.message : "Something went wrong.");
      setMessages(() => conversation.slice(0, -1)); // drop the unanswered question
      setDraft(text);
    } finally {
      setIsSending(false);
    }
  }

  if (configured === false) {
    return (
      <Notice tone="info">
        The AI explainer isn&apos;t set up on this server yet. It needs an LLM API key (<code>LLM_API_KEY</code>) in{" "}
        <code>.env</code> locally or in the Vercel project&apos;s environment variables. See <code>.env.example</code>.
      </Notice>
    );
  }

  return (
    <div className="grid gap-5">
      <Notice tone="info">
        The explainer answers using your current results and explains concepts. It is educational only: it won&apos;t
        recommend buying or selling, and it can&apos;t predict returns. AI answers can be wrong, so check them against
        the numbers in the other tabs.
      </Notice>

      {!context && <p className="text-sm text-ink-muted">Run an analysis first so the explainer can refer to your numbers. You can still ask about concepts.</p>}

      <Card>
        <div className="grid max-h-[480px] min-h-[200px] gap-3 overflow-y-auto pr-1" aria-live="polite">
          {messages.length === 0 && (
            <div className="grid gap-2">
              <p className="text-sm text-ink-muted">Try one of these:</p>
              <div className="flex flex-wrap gap-2">
                {STARTER_QUESTIONS.map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => send(question)}
                    disabled={isSending}
                    className="rounded-full border border-line px-3 py-1.5 text-left text-sm text-ink hover:border-accent hover:text-accent disabled:opacity-50"
                  >
                    {question}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((message, index) => (
            <div key={index} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${
                  message.role === "user" ? "bg-accent text-white" : "border border-line bg-page text-ink"
                }`}
              >
                {message.content || (isSending && index === messages.length - 1 ? "Thinking…" : "")}
              </div>
            </div>
          ))}
          <div ref={endRef} />
        </div>

        {error && <div className="mt-3"><Notice tone="error">{error}</Notice></div>}

        <form
          className="mt-4 flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            send(draft);
          }}
        >
          <label className="sr-only" htmlFor="chat-question">Your question</label>
          <input
            id="chat-question"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            maxLength={MAX_QUESTION_CHARS}
            placeholder="Ask about your results or a concept…"
            className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink"
          />
          <button
            type="submit"
            disabled={isSending || !draft.trim()}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSending ? "…" : "Send"}
          </button>
        </form>
        <p className="mt-1 text-right text-xs text-ink-muted">{draft.length}/{MAX_QUESTION_CHARS}</p>
      </Card>
    </div>
  );
}
