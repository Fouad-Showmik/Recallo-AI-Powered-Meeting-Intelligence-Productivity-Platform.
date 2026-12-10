
import { useEffect, useMemo, useState } from "react";

import {
    AlertCircle,
    ChevronRight,
    Clipboard,
    FileText,
    LoaderCircle,
    RefreshCw,
    Webhook,
} from "lucide-react";

import {
    generateTranscripTonicWebhookSecret,
    getTranscript,
    getTranscripTonicWebhookStatus,
    getTranscripTonicWebhookUrl,
    listTranscripts,
} from "../api/transcripts";

import type {
    TranscriptDetail,
    TranscriptListItem,
    TranscriptProcessingStatus,
    WebhookConfigurationStatus,
} from "../api/transcripts";


function formatDate(value: string | null): string {
    if (!value) return "Not available";

    return new Intl.DateTimeFormat("en", {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(new Date(value));
}


function statusStyle(status: TranscriptProcessingStatus): string {
    const styles: Record<TranscriptProcessingStatus, string> = {
        completed: "bg-emerald-50 text-emerald-700",
        processing: "bg-blue-50 text-blue-700",
        pending: "bg-amber-50 text-amber-700",
        unmatched_meeting: "bg-orange-50 text-orange-700",
        failed: "bg-red-50 text-red-700",
    };

    return styles[status];
}


export default function TranscriptsPage() {
    const [transcripts, setTranscripts] = useState<TranscriptListItem[]>([]);
    const [selected, setSelected] = useState<TranscriptDetail | null>(null);
    const [selectedId, setSelectedId] = useState<string | null>(null);

    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [detailLoading, setDetailLoading] = useState(false);

    const [error, setError] = useState<string | null>(null);

    const [search, setSearch] = useState("");

    const [filter, setFilter] = useState<
        "all" | TranscriptProcessingStatus
    >("all");

    const [webhookStatus, setWebhookStatus] =
        useState<WebhookConfigurationStatus | null>(null);

    const [webhookLoading, setWebhookLoading] = useState(true);

    const [generatedSecret, setGeneratedSecret] = useState<string | null>(null);
    const [secretMessage, setSecretMessage] = useState<string | null>(null);

    const [generatingSecret, setGeneratingSecret] = useState(false);
    const [copied, setCopied] = useState(false);

    const generatedWebhookUrl =
        webhookStatus && generatedSecret
            ? getTranscripTonicWebhookUrl(
                webhookStatus,
                generatedSecret,
            )
            : null;


    useEffect(() => {
        let active = true;

        listTranscripts()
            .then((response) => {
                if (active) setTranscripts(response.items);
            })
            .catch((err: unknown) => {
                if (active) {
                    setError(
                        err instanceof Error
                            ? err.message
                            : "Unable to load transcripts.",
                    );
                }
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        getTranscripTonicWebhookStatus()
            .then((response) => {
                if (active) setWebhookStatus(response);
            })
            .catch((err: unknown) => {
                if (active) {
                    setSecretMessage(
                        err instanceof Error
                            ? err.message
                            : "Unable to check integration status.",
                    );
                }
            })
            .finally(() => {
                if (active) setWebhookLoading(false);
            });

        return () => {
            active = false;
        };
    }, []);


    async function refreshTranscripts() {
        setRefreshing(true);
        setError(null);

        try {
            const response = await listTranscripts();
            setTranscripts(response.items);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to refresh transcripts.",
            );
        } finally {
            setRefreshing(false);
        }
    }


    async function openTranscript(id: string) {
        setSelectedId(id);
        setSelected(null);
        setDetailLoading(true);
        setError(null);

        try {
            setSelected(await getTranscript(id));
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load transcript details.",
            );
        } finally {
            setDetailLoading(false);
        }
    }


    async function generateSecret() {
        if (webhookStatus?.configured) {
            const confirmed = window.confirm(
                "Rotating this secret immediately invalidates " +
                "the current TranscripTonic credential. Continue?",
            );

            if (!confirmed) return;
        }

        setGeneratingSecret(true);
        setGeneratedSecret(null);
        setSecretMessage(null);
        setCopied(false);

        try {
            const response =
                await generateTranscripTonicWebhookSecret();

            setGeneratedSecret(response.secret);
            setSecretMessage(response.message);

            setWebhookStatus((current) =>
                current
                    ? { ...current, configured: true }
                    : current,
            );
        } catch (err) {
            setSecretMessage(
                err instanceof Error
                    ? err.message
                    : "Unable to generate the webhook secret.",
            );
        } finally {
            setGeneratingSecret(false);
        }
    }


    async function copySecret() {
        if (!generatedWebhookUrl) return;

        try {
            await navigator.clipboard.writeText(
                generatedWebhookUrl,
            );

            setCopied(true);
        } catch {
            setSecretMessage(
                "Unable to copy the webhook URL. Please copy it manually.",
            );
        }
    }


    const filteredTranscripts = useMemo(() => {
        const query = search.trim().toLowerCase();

        return transcripts.filter((item) => {
            const matchesStatus =
                filter === "all" ||
                item.processing_status === filter;

            const matchesSearch =
                !query ||
                item.meeting_title.toLowerCase().includes(query) ||
                (item.summary_text || "").toLowerCase().includes(query);

            return matchesStatus && matchesSearch;
        });
    }, [transcripts, search, filter]);


    const counts = {
        completed: transcripts.filter(
            (item) => item.processing_status === "completed",
        ).length,

        processing: transcripts.filter(
            (item) =>
                ["pending", "processing"].includes(item.processing_status),
        ).length,

        unmatched: transcripts.filter(
            (item) => item.processing_status === "unmatched_meeting",
        ).length,

        failed: transcripts.filter(
            (item) => item.processing_status === "failed",
        ).length,
    };


    return (
        <div className="space-y-6">

            {/* Page heading */}

            <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">

                <div>
                    <p className="text-sm font-semibold text-indigo-600">
                        MEETING INTELLIGENCE
                    </p>

                    <h1 className="mt-2 text-3xl font-bold text-slate-900">
                        Transcripts
                    </h1>

                    <p className="mt-2 text-sm text-slate-500">
                        Review transcripts, AI summaries, decisions and action items.
                    </p>
                </div>

                <button
                    type="button"
                    onClick={() => void refreshTranscripts()}
                    disabled={refreshing}
                    className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                    <RefreshCw
                        size={17}
                        className={refreshing ? "animate-spin" : ""}
                    />
                    Refresh
                </button>

            </header>


            {/* Errors */}

            {error && (
                <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                    <AlertCircle size={18} className="mt-0.5 shrink-0" />
                    {error}
                </div>
            )}


            {/* TranscripTonic integration */}

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">

                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">

                    <div className="flex items-start gap-3">

                        <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
                            <Webhook size={21} />
                        </div>

                        <div>
                            <h2 className="font-semibold text-slate-900">
                                TranscripTonic connection
                            </h2>

                            <p className="mt-1 text-sm text-slate-500">
                                Send completed meeting transcripts to Recallo automatically.
                            </p>
                        </div>

                    </div>

                    {webhookLoading ? (
                        <span className="text-sm text-slate-500">
                            Checking connection…
                        </span>
                    ) : (
                        <span
                            className={`w-fit rounded-full px-3 py-1 text-xs font-semibold ${webhookStatus?.configured
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-amber-50 text-amber-700"
                                }`}
                        >
                            {webhookStatus?.configured
                                ? "Secret configured"
                                : "Setup required"}
                        </span>
                    )}

                </div>


                {webhookStatus && (
                    <div className="mt-5 grid gap-4 md:grid-cols-2">

                        <div className="min-w-0">

                            <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                                Webhook URL
                            </label>

                            <div className="break-all rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-700">

                                {generatedWebhookUrl || (
                                    webhookStatus.configured
                                        ? "Already configured. Your existing URL remains saved in TranscripTonic."
                                        : "Generate a webhook URL to connect TranscripTonic."
                                )}

                            </div>

                        </div>

                        <div>

                            <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                                Authentication
                            </label>

                            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-700">
                                URL token authentication. No custom header required.
                            </div>

                        </div>

                    </div>
                )}


                <div className="mt-4 flex flex-wrap items-center gap-3">

                    <button
                        type="button"
                        onClick={() => void generateSecret()}
                        disabled={
                            webhookLoading ||
                            generatingSecret ||
                            !webhookStatus
                        }
                        className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                        {generatingSecret && (
                            <LoaderCircle
                                size={16}
                                className="animate-spin"
                            />
                        )}

                        {webhookStatus?.configured
                            ? "Rotate webhook URL"
                            : "Generate webhook URL"}
                    </button>

                    {generatedSecret && (
                        <button
                            type="button"
                            onClick={() => void copySecret()}
                            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                        >
                            <Clipboard size={16} />
                            {copied ? "Copied" : "Copy webhook URL"}
                        </button>
                    )}

                </div>


                {generatedWebhookUrl && (
                    <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4">

                        <p className="text-sm font-semibold text-amber-900">
                            Copy this complete URL into TranscripTonic.
                        </p>

                        <code className="mt-2 block break-all rounded-lg bg-white p-3 text-xs text-slate-800">
                            {generatedWebhookUrl}
                        </code>

                        <p className="mt-2 text-xs text-amber-800">
                            This URL contains your private webhook credential.
                            Save it in TranscripTonic. It will not be displayed
                            again after leaving this page unless you rotate it.
                        </p>

                    </div>
                )}

                {secretMessage && (
                    <p className="mt-3 text-sm text-slate-600">
                        {secretMessage}
                    </p>
                )}

                <p className="mt-4 text-xs leading-5 text-slate-500">
                    Paste the complete webhook URL into TranscripTonic.
                    Enable automatic transcript posting and select either
                    Simple or Advanced webhook body. Recallo accepts both
                    formats and does not require a custom HTTP header.
                </p>

            </section>


            {/* Processing summary */}

            <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">

                {[
                    {
                        label: "Completed",
                        value: counts.completed,
                        color: "text-emerald-700",
                    },
                    {
                        label: "Pending / processing",
                        value: counts.processing,
                        color: "text-blue-700",
                    },
                    {
                        label: "Unmatched meetings",
                        value: counts.unmatched,
                        color: "text-orange-700",
                    },
                    {
                        label: "Failed",
                        value: counts.failed,
                        color: "text-red-700",
                    },
                ].map((item) => (
                    <div
                        key={item.label}
                        className="rounded-xl border border-slate-200 bg-white p-4"
                    >
                        <p className="text-sm text-slate-500">
                            {item.label}
                        </p>

                        <p className={`mt-2 text-2xl font-bold ${item.color}`}>
                            {item.value}
                        </p>
                    </div>
                ))}

            </section>


            {/* Transcript list */}

            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">

                <div className="flex flex-col justify-between gap-3 border-b border-slate-200 p-5 lg:flex-row lg:items-center">

                    <div>
                        <h2 className="font-bold text-slate-900">
                            Meeting transcripts
                        </h2>

                        <p className="mt-1 text-sm text-slate-500">
                            {filteredTranscripts.length} of {transcripts.length} transcripts
                        </p>
                    </div>

                    <div className="flex flex-col gap-2 sm:flex-row">

                        <input
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                            placeholder="Search transcripts…"
                            className="min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500 sm:w-64"
                        />

                        <select
                            value={filter}
                            onChange={(event) =>
                                setFilter(
                                    event.target.value as "all" | TranscriptProcessingStatus,
                                )
                            }
                            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
                        >
                            <option value="all">All statuses</option>
                            <option value="pending">Pending</option>
                            <option value="processing">Processing</option>
                            <option value="completed">Completed</option>
                            <option value="unmatched_meeting">Unmatched meeting</option>
                            <option value="failed">Failed</option>
                        </select>

                    </div>

                </div>


                <div className="divide-y divide-slate-100">

                    {loading ? (

                        <div className="flex items-center justify-center gap-2 p-12 text-sm text-slate-500">
                            <LoaderCircle size={18} className="animate-spin" />
                            Loading transcripts…
                        </div>

                    ) : filteredTranscripts.length === 0 ? (

                        <div className="px-6 py-14 text-center">

                            <FileText size={36} className="mx-auto text-slate-300" />

                            <h3 className="mt-4 font-semibold text-slate-800">
                                No transcripts yet
                            </h3>

                            <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-500">
                                When TranscripTonic sends a completed transcript
                                and Recallo matches it to a meeting, it will
                                appear here. Keep the transcript worker running
                                so AI processing can begin.
                            </p>

                        </div>

                    ) : filteredTranscripts.map((item) => (

                        <button
                            key={item.id}
                            type="button"
                            onClick={() => void openTranscript(item.id)}
                            className={`flex w-full items-start gap-3 p-5 text-left transition hover:bg-slate-50 ${selectedId === item.id
                                ? "bg-indigo-50/50"
                                : ""
                                }`}
                        >

                            <div className="mt-0.5 rounded-lg bg-indigo-50 p-2 text-indigo-600">
                                <FileText size={18} />
                            </div>

                            <div className="min-w-0 flex-1">

                                <div className="flex flex-wrap items-center gap-2">

                                    <h3 className="font-semibold text-slate-900">
                                        {item.meeting_title}
                                    </h3>

                                    <span
                                        className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${statusStyle(item.processing_status)}`}
                                    >
                                        {item.processing_status.replaceAll("_", " ")}
                                    </span>

                                </div>

                                <p className="mt-1 text-xs text-slate-500">
                                    {item.meeting_platform || item.provider}
                                    {" · Received "}
                                    {formatDate(item.received_at)}
                                </p>

                                {item.summary_text && (
                                    <p className="mt-2 line-clamp-2 text-sm text-slate-600">
                                        {item.summary_text}
                                    </p>
                                )}

                                {item.processing_error && (
                                    <p className="mt-2 text-xs text-red-600">
                                        {item.processing_error}
                                    </p>
                                )}

                            </div>

                            <ChevronRight
                                size={18}
                                className="mt-1 shrink-0 text-slate-400"
                            />

                        </button>

                    ))}

                </div>

            </section>


            {/* Selected transcript details */}

            {(detailLoading || selected) && (

                <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">

                    {detailLoading ? (

                        <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
                            <LoaderCircle size={18} className="animate-spin" />
                            Loading transcript details…
                        </div>

                    ) : selected && (

                        <>

                            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">

                                <div>
                                    <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
                                        Transcript details
                                    </p>

                                    <h2 className="mt-1 text-xl font-bold text-slate-900">
                                        {selected.meeting_title}
                                    </h2>

                                    <p className="mt-1 text-sm text-slate-500">
                                        {formatDate(selected.started_at)}
                                        {" · "}
                                        {selected.meeting_platform || selected.provider}
                                    </p>
                                </div>

                                <span
                                    className={`w-fit rounded-full px-3 py-1 text-xs font-semibold capitalize ${statusStyle(selected.processing_status)}`}
                                >
                                    {selected.processing_status.replaceAll("_", " ")}
                                </span>

                            </div>


                            {selected.summary_text ? (

                                <div>
                                    <h3 className="font-semibold text-slate-900">
                                        AI summary
                                    </h3>

                                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                                        {selected.summary_text}
                                    </p>
                                </div>

                            ) : (

                                <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
                                    {selected.processing_status === "unmatched_meeting"
                                        ? "This transcript has not been matched to a Recallo meeting. Check that TranscripTonic includes the correct Google Calendar event ID or Google Meet URL."
                                        : selected.processing_error ||
                                        "AI analysis will appear here after transcript processing finishes."}
                                </div>

                            )}


                            {selected.decisions.length > 0 && (

                                <div>
                                    <h3 className="font-semibold text-slate-900">
                                        Decisions
                                    </h3>

                                    <ul className="mt-2 space-y-2">
                                        {selected.decisions.map((decision) => (
                                            <li
                                                key={decision.id}
                                                className="rounded-lg bg-slate-50 p-3 text-sm text-slate-700"
                                            >
                                                {decision.decision_text}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                            )}


                            {selected.action_items.length > 0 && (

                                <div>
                                    <h3 className="font-semibold text-slate-900">
                                        Action items
                                    </h3>

                                    <div className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200">

                                        {selected.action_items.map((item) => (

                                            <div key={item.id} className="p-3">

                                                <p className="text-sm font-medium text-slate-800">
                                                    {item.description}
                                                </p>

                                                <p className="mt-1 text-xs text-slate-500">
                                                    {item.assignee_name ||
                                                        item.assignee_email ||
                                                        "Unassigned"}

                                                    {item.due_date
                                                        ? ` · Due ${item.due_date}`
                                                        : " · No deadline"}

                                                    {" · "}
                                                    {item.status}
                                                </p>

                                            </div>

                                        ))}

                                    </div>
                                </div>

                            )}


                            <details className="rounded-lg border border-slate-200">

                                <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-slate-700">
                                    View original transcript
                                </summary>

                                <pre className="max-h-[480px] overflow-auto whitespace-pre-wrap break-words border-t border-slate-200 bg-slate-50 p-4 text-xs leading-6 text-slate-700">
                                    {selected.raw_transcript}
                                </pre>

                            </details>

                        </>

                    )}

                </section>

            )}

        </div>
    );
}
