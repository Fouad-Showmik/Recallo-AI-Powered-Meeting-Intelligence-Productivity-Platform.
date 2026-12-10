import { useCallback, useEffect, useState } from "react";
import {
    Activity,
    ArrowRight,
    CalendarDays,
    CheckCircle2,
    Clock3,
    FileText,
    ListChecks,
    RefreshCw,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { LucideIcon } from "lucide-react";

import { getAnalyticsOverview } from "../api/analytics";
import { listActionItems } from "../api/actionItems";
import type { ActionItem } from "../api/actionItems";
import { listMeetings } from "../api/meetings";
import { listTranscripts } from "../api/transcripts";
import type { Meeting, AnalyticsOverview } from "../types/api";
import type { TranscriptListItem } from "../api/transcripts";
import { useAuth } from "../hooks/useAuth";

interface DashboardData {
    overview: AnalyticsOverview;
    upcomingMeetings: Meeting[];
    recentTranscripts: TranscriptListItem[];
    openActionItems: ActionItem[];
}

function formatDateTime(value: string, timezone: string): string {
    return new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: timezone,
    }).format(new Date(value));
}

function formatDate(value: string): string {
    return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(new Date(`${value}T12:00:00`));
}

async function fetchDashboardData(): Promise<DashboardData> {
    const [overview, meetingResponse, transcriptResponse, actionResponse] = await Promise.all([
        getAnalyticsOverview(),
        listMeetings(),
        listTranscripts(),
        listActionItems(),
    ]);

    const now = Date.now();
    const orderedMeetings = [...meetingResponse.items].sort(
        (a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime(),
    );
    const upcomingMeetings = orderedMeetings.filter(
        (meeting) => meeting.status === "scheduled" && new Date(meeting.start_at).getTime() >= now,
    ).slice(0, 5);
    return {
        overview,
        upcomingMeetings,
        recentTranscripts: transcriptResponse.items.slice(0, 5),
        openActionItems: actionResponse.items
            .filter((item) => item.status === "open" || item.status === "in_progress")
            .slice(0, 5),
    };
}

function MetricCard({
    label,
    value,
    detail,
    icon: Icon,
    tone,
}: {
    label: string;
    value: string;
    detail: string;
    icon: LucideIcon;
    tone: string;
}) {
    return (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start justify-between"><div><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold tracking-tight text-slate-900">{value}</p></div><div className={`rounded-xl p-3 ${tone}`}><Icon size={21} /></div></div>
            <p className="mt-4 text-xs text-slate-500">{detail}</p>
        </div>
    );
}

function LoadingDashboard() {
    return <div className="animate-pulse space-y-6"><div className="h-20 rounded-2xl bg-slate-200" /><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: 4 }).map((_, index) => <div key={index} className="h-36 rounded-2xl bg-slate-200" />)}</div><div className="grid gap-5 xl:grid-cols-2"><div className="h-72 rounded-2xl bg-slate-200" /><div className="h-72 rounded-2xl bg-slate-200" /></div></div>;
}

function PanelHeading({ title, to }: { title: string; to: string }) {
    return <div className="flex items-center justify-between gap-3"><h2 className="text-lg font-bold text-slate-900">{title}</h2><Link to={to} className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-600 hover:text-indigo-700">View all <ArrowRight size={15} /></Link></div>;
}

function transcriptStatus(status: string): string {
    if (status === "completed") return "bg-emerald-50 text-emerald-700";
    if (status === "failed") return "bg-red-50 text-red-700";
    if (status === "processing") return "bg-blue-50 text-blue-700";
    return "bg-amber-50 text-amber-700";
}

export default function DashboardPage() {
    const { user } = useAuth();
    const [data, setData] = useState<DashboardData | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    const loadDashboard = useCallback(async () => {
        try {
            const response = await fetchDashboardData();
            setData(response);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load your workspace.");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        let active = true;
        fetchDashboardData()
            .then((response) => {
                if (active) {
                    setData(response);
                    setError(null);
                }
            })
            .catch((err: unknown) => {
                if (active) setError(err instanceof Error ? err.message : "Unable to load your workspace.");
            })
            .finally(() => {
                if (active) setLoading(false);
            });
        return () => { active = false; };
    }, []);

    if (loading && !data) return <LoadingDashboard />;

    if (!data) {
        return <div className="rounded-2xl border border-red-200 bg-white p-8 text-center"><Activity className="mx-auto text-red-500" size={30} /><h2 className="mt-4 font-semibold text-slate-900">Unable to load workspace</h2><p className="mt-2 text-sm text-slate-500">{error ?? "Something went wrong."}</p><button type="button" onClick={() => { setLoading(true); void loadDashboard(); }} className="mt-5 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white">Try again</button></div>;
    }

    const firstName = user?.display_name?.trim().split(/\s+/)[0] || "there";
    const { overview } = data;
    const timezone = user?.timezone ?? "Asia/Dhaka";

    return (
        <div className="space-y-7">
            <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
                <div><p className="text-sm font-semibold text-indigo-600">YOUR WORKSPACE</p><h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">Welcome back, {firstName}</h1><p className="mt-2 text-sm text-slate-500">Your next meetings and latest meeting intelligence, in one place.</p><p className="mt-2 text-xs text-slate-400">Reporting period: {formatDate(overview.start_date)} – {formatDate(overview.end_date)}</p></div>
                <button type="button" onClick={() => { setLoading(true); void loadDashboard(); }} disabled={loading} className="inline-flex w-fit items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-60"><RefreshCw size={16} className={loading ? "animate-spin" : ""} />Refresh data</button>
            </section>

            {error && <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">The latest refresh failed. Showing the previous successful data.</div>}

            <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard label="Meetings" value={overview.total_meetings.toLocaleString()} detail={`${overview.upcoming_meetings} upcoming · ${overview.past_meetings} past`} icon={CalendarDays} tone="bg-indigo-50 text-indigo-600" />
                <MetricCard label="Completed transcripts" value={overview.completed_transcripts.toLocaleString()} detail={`${overview.total_transcripts} transcripts in the reporting period`} icon={FileText} tone="bg-emerald-50 text-emerald-600" />
                <MetricCard label="Open action items" value={overview.open_action_items.toLocaleString()} detail="Tasks waiting for follow-up" icon={ListChecks} tone="bg-amber-50 text-amber-600" />
                <MetricCard label="Overdue tasks" value={overview.overdue_action_items.toLocaleString()} detail="Open tasks past their deadline" icon={Clock3} tone="bg-rose-50 text-rose-600" />
            </section>

            <section className="grid gap-5 xl:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <PanelHeading title="Upcoming meetings" to="/meetings" />
                    <div className="mt-4 divide-y divide-slate-100">
                        {data.upcomingMeetings.length ? data.upcomingMeetings.map((meeting) => <div key={meeting.id} className="flex items-start gap-3 py-4 first:pt-1"><div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600"><CalendarDays size={18} /></div><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-900">{meeting.title}</p><p className="mt-1 text-xs text-slate-500">{formatDateTime(meeting.start_at, timezone)} · {meeting.attendees.length} attendees</p></div><span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">Scheduled</span></div>) : <p className="py-9 text-center text-sm text-slate-500">No upcoming meetings. Your scheduled meetings will appear here.</p>}
                    </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <PanelHeading title="Recent transcripts" to="/transcripts" />
                    <div className="mt-4 divide-y divide-slate-100">
                        {data.recentTranscripts.length ? data.recentTranscripts.map((transcript) => <div key={transcript.id} className="flex items-start gap-3 py-4 first:pt-1"><div className="rounded-xl bg-slate-100 p-2.5 text-slate-600"><FileText size={18} /></div><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-900">{transcript.meeting_title}</p><p className="mt-1 line-clamp-2 text-xs text-slate-500">{transcript.summary_text || "Summary will be available after processing."}</p></div><span className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold ${transcriptStatus(transcript.processing_status)}`}>{transcript.processing_status.replaceAll("_", " ")}</span></div>) : <p className="py-9 text-center text-sm text-slate-500">No transcripts received yet.</p>}
                    </div>
                </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <PanelHeading title="Action items needing attention" to="/action-items" />
                <div className="mt-4 divide-y divide-slate-100">
                    {data.openActionItems.length ? data.openActionItems.map((item: ActionItem) => <div key={item.id} className="flex flex-col gap-2 py-3 first:pt-1 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0"><p className="text-sm font-semibold text-slate-900">{item.description}</p><p className="mt-1 text-xs text-slate-500">{item.meeting_title} · {item.assignee_name || "Unassigned"}</p></div><span className={`w-fit rounded-full px-2.5 py-1 text-xs font-semibold ${item.status === "in_progress" ? "bg-blue-50 text-blue-700" : "bg-amber-50 text-amber-700"}`}>{item.status === "in_progress" ? "In progress" : "Open"}</span></div>) : <div className="flex items-center gap-2 py-8 text-sm text-slate-500"><CheckCircle2 size={17} className="text-emerald-600" />No outstanding action items.</div>}
                </div>
            </section>
        </div>
    );
}
