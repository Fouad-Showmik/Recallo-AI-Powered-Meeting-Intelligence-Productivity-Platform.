import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import {
    AlertCircle,
    Bot,
    CalendarClock,
    CheckCircle2,
    Clock3,
    LoaderCircle,
    Plus,
    Send,
    Sparkles,
    Users,
    XCircle,
} from "lucide-react";

import {
    getAgentThread,
    sendAgentMessage,
    submitAgentApproval,
} from "../api/agent";

import type {
    AgentAvailableSlot,
    AgentWorkflowResponse,
} from "../api/agent";
import { getPromptSuggestions } from "../api/prompts";
import type { PromptSuggestion } from "../api/prompts";


interface ChatMessage {
    id: string;
    role: "user" | "assistant";
    content: string;
    workflow?: AgentWorkflowResponse;
}

interface PendingApproval {
    messageId: string;
    workflow: AgentWorkflowResponse;
}


function formatSlot(slot: AgentAvailableSlot): string {
    const start = new Intl.DateTimeFormat("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZone: slot.timezone,
    }).format(new Date(slot.start_at));

    const end = new Intl.DateTimeFormat("en-US", {
        hour: "numeric",
        minute: "2-digit",
        timeZone: slot.timezone,
    }).format(new Date(slot.end_at));

    return `${start} – ${end}`;
}


export default function AssistantPage() {
    const [messages, setMessages] = useState<ChatMessage[]>([
        {
            id: "welcome",
            role: "assistant",
            content:
                "Hi! I'm Recallo. I can schedule meetings, check your availability, and answer questions about your previous meetings. What would you like to do?",
        },
    ]);

    const [threadId, setThreadId] = useState<string | null>(null);

    const [input, setInput] = useState("");

    const [sending, setSending] = useState(false);
    const [restoring, setRestoring] = useState(true);
    const [approvalBusy, setApprovalBusy] = useState(false);

    const [pendingApproval, setPendingApproval] =
        useState<PendingApproval | null>(null);

    const [error, setError] = useState<string | null>(null);
    const [suggestions, setSuggestions] = useState<PromptSuggestion[]>([]);

    const bottomRef = useRef<HTMLDivElement>(null);


    // Restore the latest workflow after a browser refresh.
    useEffect(() => {
        let active = true;

        const savedThreadId = window.sessionStorage.getItem(
            "recallo_agent_thread_id",
        );

        Promise.resolve(savedThreadId)
            .then((savedId) =>
                savedId ? getAgentThread(savedId) : null,
            )
            .then((response) => {
                if (!active || !response) return;

                setThreadId(response.thread_id);

                const messageId = crypto.randomUUID();

                setMessages([
                    {
                        id: messageId,
                        role: "assistant",
                        content: response.available_slots.length > 0
                            ? "I found some available times. Which one would you prefer?"
                            : response.response_text ||
                            "Your previous workflow has been restored.",
                        workflow: response,
                    },
                ]);

                setPendingApproval(
                    response.approval_required
                        ? { messageId, workflow: response }
                        : null,
                );
            })
            .catch(() => {
                window.sessionStorage.removeItem(
                    "recallo_agent_thread_id",
                );
            })
            .finally(() => {
                if (active) setRestoring(false);
            });

        return () => {
            active = false;
        };
    }, []);


    // Load assistant suggestions centrally from MCP Prompts.
    useEffect(() => {
        let active = true;

        getPromptSuggestions("assistant")
            .then((response) => {
                if (active) setSuggestions(response.items);
            })
            .catch(() => {
                // The assistant remains usable if MCP prompts are unavailable.
                if (active) setSuggestions([]);
            });

        return () => {
            active = false;
        };
    }, []);

    // Scroll to the latest conversation message.
    useEffect(() => {
        bottomRef.current?.scrollIntoView({
            behavior: "smooth",
        });
    }, [messages, sending, approvalBusy]);


    function addAssistantMessage(
        response: AgentWorkflowResponse,
    ) {
        const messageId = crypto.randomUUID();

        const message: ChatMessage = {
            id: messageId,
            role: "assistant",
            content: response.available_slots.length > 0
                ? "I found some available times. Which one would you prefer?"
                : response.response_text ||
                "I've processed your request.",
            workflow: response,
        };

        setThreadId(response.thread_id);

        window.sessionStorage.setItem(
            "recallo_agent_thread_id",
            response.thread_id,
        );

        setMessages((current) => [
            ...current,
            message,
        ]);

        setPendingApproval(
            response.approval_required
                ? {
                    messageId,
                    workflow: response,
                }
                : null,
        );
    }


    // Send a natural-language message to LangGraph.
    async function sendMessage(messageText: string) {
        const text = messageText.trim();

        if (
            !text ||
            sending ||
            restoring ||
            approvalBusy ||
            pendingApproval
        ) {
            return;
        }

        setError(null);
        setInput("");
        setSending(true);

        setMessages((current) => [
            ...current,
            {
                id: crypto.randomUUID(),
                role: "user",
                content: text,
            },
        ]);

        try {
            const response = await sendAgentMessage(
                text,
                threadId ?? undefined,
            );

            addAssistantMessage(response);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to contact Recallo.",
            );
        } finally {
            setSending(false);
        }
    }


    // Approve or reject the pending LangGraph action.
    async function handleApproval(approved: boolean) {
        if (
            !threadId ||
            !pendingApproval ||
            approvalBusy ||
            restoring
        ) {
            return;
        }

        setError(null);
        setApprovalBusy(true);

        try {
            const response = await submitAgentApproval(
                threadId,
                approved,
            );

            // This may return another approval request.
            // Example: save a new participant, then approve
            // the actual meeting creation.
            addAssistantMessage(response);

        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to submit your approval.",
            );
        } finally {
            setApprovalBusy(false);
        }
    }


    // Continue scheduling using the selected Calendar slot.
    function handleSlotSelection(slot: AgentAvailableSlot) {
        // Preserve the timezone offset returned by Calendar.
        // Converting it to UTC may prevent the backend from
        // matching the selected slot.
        void sendMessage(
            `I choose the slot from ${slot.start_at} to ${slot.end_at} (${slot.timezone}). Please continue scheduling the meeting.`,
        );
    }

    function handleNewChat() {
        if (sending || approvalBusy || restoring) {
            return;
        }

        if (pendingApproval) {
            const confirmed = window.confirm(
                "You have a pending approval. Starting a new chat " +
                "will leave that conversation without approving it. Continue?"
            );

            if (!confirmed) {
                return;
            }
        }

        // Remove the previous conversation reference.
        window.sessionStorage.removeItem(
            "recallo_agent_thread_id"
        );

        // Reset conversation state.
        setThreadId(null);
        setPendingApproval(null);
        setInput("");
        setError(null);

        // Start a fresh conversation.
        setMessages([
            {
                id: "welcome",
                role: "assistant",
                content:
                    "Hi! I'm Recallo. I can schedule meetings, " +
                    "check your availability, and answer questions " +
                    "about your previous meetings. What would you " +
                    "like to do?",
            },
        ]);
    }


    function handleSubmit(
        event: FormEvent<HTMLFormElement>,
    ) {
        event.preventDefault();
        void sendMessage(input);
    }


    return (
        <div className="mx-auto flex min-h-[calc(100vh-10rem)] max-w-5xl flex-col gap-5">

            {/* Page heading */}

            <header>
                <p className="text-sm font-semibold text-indigo-600">
                    RECALLO INTELLIGENCE
                </p>

                <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
                    AI Assistant
                </h1>

                <p className="mt-2 text-sm text-slate-500">
                    Schedule meetings and get answers from your meeting history.
                </p>
            </header>


            {/* Assistant workspace */}

            <section className="flex min-h-[620px] flex-1 flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">

                {/* Assistant header */}

                <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white">
                        <Bot size={22} />
                    </div>

                    <div>
                        <h2 className="font-semibold text-slate-900">
                            Recallo Assistant
                        </h2>

                        <p className="text-xs text-slate-500">
                            Natural-language meeting assistant
                        </p>
                    </div>

                    <div className="ml-auto flex items-center gap-3">

                        <button
                            type="button"
                            onClick={handleNewChat}
                            disabled={sending || approvalBusy || restoring}
                            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            <Plus size={17} />
                            New Chat
                        </button>

                        <Sparkles
                            size={16}
                            className="text-indigo-500"
                        />

                    </div>
                </div>


                {/* Conversation */}

                <div className="flex-1 space-y-5 overflow-y-auto bg-slate-50/70 px-4 py-6 sm:px-6">

                    {messages.map((message) => (
                        <div key={message.id} className="space-y-3">

                            {!(
                                message.workflow?.workflow_status === "completed" &&
                                message.workflow.intent === "schedule_meeting" &&
                                message.workflow.created_meeting
                            ) && (
                                    <div
                                        className={`flex ${message.role === "user"
                                            ? "justify-end"
                                            : "justify-start"
                                            }`}
                                    >
                                        <div
                                            className={`max-w-[90%] rounded-2xl px-4 py-3 sm:max-w-[80%] ${message.role === "user"
                                                ? "rounded-br-md bg-indigo-600 text-white"
                                                : "rounded-bl-md border border-slate-200 bg-white text-slate-800"
                                                }`}
                                        >
                                            <p className="whitespace-pre-wrap text-sm leading-6">
                                                {message.content}
                                            </p>
                                        </div>
                                    </div>
                                )}


                            {/* Suggested meeting slots */}

                            {message.workflow?.intent === "schedule_meeting" &&
                                message.workflow.workflow_status === "awaiting_user_input" &&
                                message.workflow.available_slots.length > 0 && (

                                    <div className="ml-0 max-w-[90%] rounded-xl border border-indigo-200 bg-white p-4 sm:ml-12 sm:max-w-[80%]">

                                        <div className="mb-3 flex items-center gap-2 font-semibold text-slate-900">
                                            <CalendarClock
                                                size={17}
                                                className="text-indigo-600"
                                            />
                                            Choose an available time
                                        </div>

                                        <div className="grid gap-2 sm:grid-cols-2">
                                            {message.workflow.available_slots.slice(0, 5).map(
                                                (slot) => (
                                                    <button
                                                        key={`${slot.start_at}-${slot.end_at}`}
                                                        type="button"
                                                        disabled={
                                                            sending ||
                                                            restoring ||
                                                            Boolean(pendingApproval)
                                                        }
                                                        onClick={() =>
                                                            handleSlotSelection(slot)
                                                        }
                                                        className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5 text-left text-sm text-slate-700 hover:border-indigo-400 hover:bg-indigo-50 disabled:opacity-50"
                                                    >
                                                        <Clock3
                                                            size={15}
                                                            className="shrink-0 text-indigo-600"
                                                        />

                                                        {formatSlot(slot)}
                                                    </button>
                                                ),
                                            )}
                                            {message.workflow.available_slots.length > 5 && (
                                                <p className="mt-3 text-xs text-slate-500">
                                                    Showing 5 of{" "}
                                                    {message.workflow.available_slots.length} available slots.
                                                    Choose from the suggested times above.
                                                </p>
                                            )}
                                        </div>
                                    </div>
                                )}


                            {/* Human approval card */}

                            {pendingApproval?.messageId === message.id && (

                                <div className="ml-0 max-w-[90%] rounded-xl border border-amber-200 bg-amber-50 p-4 sm:ml-12 sm:max-w-[80%]">

                                    <div className="flex items-center gap-2 font-semibold text-amber-900">
                                        <AlertCircle size={18} />

                                        {pendingApproval.workflow.approval_request?.action === "confirm_participant"
                                            ? "Save participant?"
                                            : "Meeting approval required"}
                                    </div>

                                    <p className="mt-2 text-sm leading-6 text-amber-900">
                                        {pendingApproval.workflow.approval_request?.summary ||
                                            "Review and approve this action."}
                                    </p>

                                    {pendingApproval.workflow.resolved_participants.length > 0 && (
                                        <div className="mt-3 flex flex-wrap gap-2">
                                            {pendingApproval.workflow.resolved_participants.map(
                                                (person) => (
                                                    <span
                                                        key={person.email || person.participant_id}
                                                        className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-xs text-slate-600"
                                                    >
                                                        <Users size={12} />
                                                        {person.display_name || person.email}
                                                    </span>
                                                ),
                                            )}
                                        </div>
                                    )}

                                    <div className="mt-4 flex flex-wrap gap-2">

                                        <button
                                            type="button"
                                            disabled={approvalBusy || restoring}
                                            onClick={() =>
                                                void handleApproval(true)
                                            }
                                            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                                        >
                                            {approvalBusy ? (
                                                <LoaderCircle
                                                    size={16}
                                                    className="animate-spin"
                                                />
                                            ) : (
                                                <CheckCircle2 size={16} />
                                            )}
                                            Approve
                                        </button>

                                        <button
                                            type="button"
                                            disabled={approvalBusy || restoring}
                                            onClick={() =>
                                                void handleApproval(false)
                                            }
                                            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                                        >
                                            <XCircle size={16} />
                                            Reject
                                        </button>

                                    </div>
                                </div>
                            )}


                            {/* Successful meeting creation */}

                            {message.workflow?.workflow_status === "completed" &&
                                message.workflow.intent === "schedule_meeting" &&
                                message.workflow.created_meeting && (

                                    <div className="ml-0 max-w-[90%] rounded-xl border border-emerald-200 bg-emerald-50 p-4 sm:ml-12 sm:max-w-[80%]">

                                        <div className="flex items-center gap-2 font-semibold text-emerald-900">
                                            <CheckCircle2 size={18} />
                                            Meeting created successfully
                                        </div>

                                        <p className="mt-2 text-sm font-medium text-emerald-900">
                                            {message.workflow.created_meeting.title ||
                                                "Your meeting has been scheduled."}
                                        </p>

                                        <div className="mt-4 flex flex-wrap gap-4 text-sm font-semibold">

                                            {message.workflow.created_meeting.google_meet_url && (
                                                <a
                                                    href={message.workflow.created_meeting.google_meet_url}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="inline-flex items-center gap-1.5 text-indigo-700 underline hover:text-indigo-900"
                                                >
                                                    Join Google Meet
                                                </a>
                                            )}

                                            {message.workflow.created_meeting.html_link && (
                                                <a
                                                    href={message.workflow.created_meeting.html_link}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="inline-flex items-center gap-1.5 text-indigo-700 underline hover:text-indigo-900"
                                                >
                                                    Open Calendar event
                                                </a>
                                            )}

                                        </div>

                                    </div>
                                )}

                        </div>
                    ))}


                    {(restoring || sending) && (
                        <div className="flex items-center gap-2 text-sm text-slate-500">
                            <LoaderCircle
                                size={17}
                                className="animate-spin text-indigo-600"
                            />
                            {restoring
                                ? "Restoring your conversation..."
                                : "Recallo is thinking..."}
                        </div>
                    )}

                    <div ref={bottomRef} />
                </div>


                {/* API errors */}

                {error && (
                    <div className="mx-4 mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 sm:mx-6">
                        <AlertCircle
                            size={17}
                            className="mt-0.5 shrink-0"
                        />
                        {error}
                    </div>
                )}


                {/* Message input */}

                <div className="border-t border-slate-200 bg-white p-4 sm:p-5">

                    {messages.length === 1 && suggestions.length > 0 && (
                        <div className="mb-3 flex flex-wrap gap-2">
                            {suggestions.map((suggestion) => (
                                <button
                                    key={suggestion.name}
                                    type="button"
                                    disabled={sending || restoring}
                                    onClick={() => void sendMessage(suggestion.text)}
                                    title={suggestion.description || undefined}
                                    className="rounded-full border border-slate-200 px-3 py-1.5 text-xs text-slate-600 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-50"
                                >
                                    {suggestion.title}
                                </button>
                            ))}
                        </div>
                    )}

                    <form
                        onSubmit={handleSubmit}
                        className="flex items-end gap-3"
                    >
                        <textarea
                            value={input}
                            onChange={(event) =>
                                setInput(event.target.value)
                            }
                            onKeyDown={(event) => {
                                if (
                                    event.key === "Enter" &&
                                    !event.shiftKey
                                ) {
                                    event.preventDefault();
                                    void sendMessage(input);
                                }
                            }}
                            rows={2}
                            maxLength={12000}
                            disabled={
                                sending ||
                                restoring ||
                                approvalBusy ||
                                Boolean(pendingApproval)
                            }
                            placeholder={
                                pendingApproval
                                    ? "Approve or reject the pending action to continue..."
                                    : "Ask Recallo to schedule a meeting or answer a question..."
                            }
                            className="max-h-36 min-h-[52px] flex-1 resize-y rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-50"
                        />

                        <button
                            type="submit"
                            disabled={
                                !input.trim() ||
                                sending ||
                                restoring ||
                                approvalBusy ||
                                Boolean(pendingApproval)
                            }
                            className="flex h-[52px] w-[52px] shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                            aria-label="Send message"
                        >
                            {sending ? (
                                <LoaderCircle
                                    size={19}
                                    className="animate-spin"
                                />
                            ) : (
                                <Send size={19} />
                            )}
                        </button>
                    </form>

                    <p className="mt-2 text-xs text-slate-400">
                        Recallo will ask for your approval before creating a calendar event.
                    </p>

                </div>
            </section>
        </div>
    );
}