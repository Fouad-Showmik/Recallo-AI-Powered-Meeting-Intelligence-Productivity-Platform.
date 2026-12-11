import { useCallback, useEffect, useState } from "react";

import {
    Activity,
    CalendarDays,
    Clock3,
    FileCheck2,
    ListChecks,
    RefreshCw,
    Users,
} from "lucide-react";

import type { LucideIcon } from "lucide-react";

import {
    Bar,
    BarChart,
    CartesianGrid,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from "recharts";

import {
    getActionItemAnalytics,
    getAnalyticsOverview,
    getMeetingFrequency,
} from "../api/analytics";


import type {
    ActionItemAnalytics,
    AnalyticsOverview,
    GroupBy,
    MeetingFrequency,
} from "../types/api";

interface DashboardData {
    overview: AnalyticsOverview;
    frequency: MeetingFrequency;
    actionItems: ActionItemAnalytics;
}

interface MetricCardProps {
    label: string;
    value: string;
    detail: string;
    icon: LucideIcon;
    iconClass: string;
}

function formatDate(value: string): string {
    return new Intl.DateTimeFormat("en-US", {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(new Date(`${value}T12:00:00`));
}

function formatShortDate(value: string): string {
    return new Intl.DateTimeFormat("en-US", {
        day: "numeric",
        month: "short",
    }).format(new Date(`${value}T12:00:00`));
}

function MetricCard({
    label,
    value,
    detail,
    icon: Icon,
    iconClass,
}: MetricCardProps) {
    return (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
            <div className="flex items-start justify-between">
                <div>
                    <p className="text-sm font-medium text-slate-500">
                        {label}
                    </p>

                    <p className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
                        {value}
                    </p>
                </div>

                <div className={`rounded-xl p-3 ${iconClass}`}>
                    <Icon size={21} />
                </div>
            </div>

            <p className="mt-4 text-xs text-slate-500">
                {detail}
            </p>
        </div>
    );
}

async function fetchDashboardData(groupBy: GroupBy): Promise<DashboardData> {
    const [overview, frequency, actionItems] = await Promise.all([
        getAnalyticsOverview(),
        getMeetingFrequency(groupBy),
        getActionItemAnalytics(),
    ]);

    return {
        overview,
        frequency,
        actionItems,
    };
}

function LoadingDashboard() {
    return (
        <div className="animate-pulse space-y-7">
            <div className="h-20 rounded-2xl bg-slate-200" />

            <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
                {Array.from({ length: 4 }).map((_, index) => (
                    <div
                        key={index}
                        className="h-36 rounded-2xl bg-slate-200"
                    />
                ))}
            </div>

            <div className="grid gap-5 xl:grid-cols-3">
                <div className="h-80 rounded-2xl bg-slate-200 xl:col-span-2" />
                <div className="h-80 rounded-2xl bg-slate-200" />
            </div>
        </div>
    );
}

export default function AnalyticsPage() {
    const [data, setData] = useState<DashboardData | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [groupBy, setGroupBy] = useState<GroupBy>("week");

    const loadDashboard = useCallback(async () => {
        try {
            const dashboardData = await fetchDashboardData(groupBy);

            setData(dashboardData);
            setError(null);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load analytics.",
            );
        } finally {
            setLoading(false);
        }
    }, [groupBy]);

    useEffect(() => {
        let active = true;

        fetchDashboardData(groupBy)
            .then((dashboardData) => {
                if (!active) return;

                setData(dashboardData);
                setError(null);
            })
            .catch((err: unknown) => {
                if (!active) return;

                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load analytics.",
                );
            })
            .finally(() => {
                if (active) {
                    setLoading(false);
                }
            });

        return () => {
            active = false;
        };
    }, [groupBy]);

    const pageTitle = "Analytics";
    const pageSubtitle = "Explore meeting trends and team productivity.";

    const chartData =
        data?.frequency.points.map((point) => ({
            ...point,
            bucketLabel: formatShortDate(point.bucket),
        })) ?? [];

    const maxWorkload = Math.max(
        1,
        ...(data?.actionItems.assignee_workload.map(
            (item) => item.total,
        ) ?? [1]),
    );

    if (loading && !data) {
        return <LoadingDashboard />;
    }

    if (error && !data) {
        return (
            <div className="rounded-2xl border border-red-200 bg-white p-8 text-center">
                <Activity className="mx-auto text-red-500" size={32} />

                <h2 className="mt-4 text-lg font-semibold text-slate-900">
                    Unable to load analytics
                </h2>

                <p className="mt-2 text-sm text-slate-500">
                    {error}
                </p>

                <button
                    type="button"
                    onClick={() => {
                        setLoading(true);
                        setError(null);
                        void loadDashboard();
                    }}
                    className="mt-6 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                    Try again
                </button>
            </div>
        );
    }

    if (!data) {
        return null;
    }

    const { overview, actionItems } = data;

    const transcriptCompletionRate = overview.total_transcripts > 0
        ? Math.round((overview.completed_transcripts / overview.total_transcripts) * 100)
        : 0;
    const actionItemCompletionRate = actionItems.total > 0
        ? Math.round((actionItems.completed / actionItems.total) * 100)
        : 0;

    const metrics: MetricCardProps[] = [
        {
            label: "Average duration",
            value:
                overview.average_scheduled_duration_minutes !== null
                    ? `${overview.average_scheduled_duration_minutes} min`
                    : "—",
            detail: "Average scheduled meeting duration",
            icon: Clock3,
            iconClass: "bg-blue-50 text-blue-600",
        },
        {
            label: "Transcript completion",
            value: `${transcriptCompletionRate}%`,
            detail: `${overview.completed_transcripts} of ${overview.total_transcripts} transcripts completed`,
            icon: FileCheck2,
            iconClass: "bg-emerald-50 text-emerald-600",
        },
        {
            label: "Action-item completion",
            value: `${actionItemCompletionRate}%`,
            detail: `${actionItems.completed} of ${actionItems.total} tasks completed`,
            icon: ListChecks,
            iconClass: "bg-indigo-50 text-indigo-600",
        },
        {
            label: "Cancelled meetings",
            value: overview.cancelled_meetings.toLocaleString(),
            detail: `${overview.total_meetings} meetings in the reporting period`,
            icon: CalendarDays,
            iconClass: "bg-amber-50 text-amber-600",
        },
    ];

    return (
        <div className="space-y-8">
            {/* Page heading */}
            <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                    <p className="text-sm font-semibold text-indigo-600">
                        YOUR WORKSPACE
                    </p>

                    <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
                        {pageTitle}
                    </h1>

                    <p className="mt-2 text-sm text-slate-500">
                        {pageSubtitle}
                    </p>

                    <p className="mt-2 text-xs text-slate-400">
                        Reporting period: {formatDate(overview.start_date)} –{" "}
                        {formatDate(overview.end_date)}
                    </p>
                </div>

                <button
                    type="button"
                    onClick={() => {
                        setLoading(true);
                        setError(null);
                        void loadDashboard();
                    }}
                    disabled={loading}
                    className="flex w-fit items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60"
                >
                    <RefreshCw
                        size={16}
                        className={loading ? "animate-spin" : ""}
                    />
                    Refresh data
                </button>
            </section>

            {error && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                    The latest refresh failed. The displayed values are from
                    the previous successful response.
                </div>
            )}

            {/* KPI cards */}
            <section className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
                {metrics.map((metric) => (
                    <MetricCard key={metric.label} {...metric} />
                ))}
            </section>

            {/* Charts and workload */}
            <section className="grid gap-6 xl:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 xl:col-span-2">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                            <h2 className="text-lg font-bold text-slate-900">
                                Meeting frequency
                            </h2>

                            <p className="mt-1 text-sm text-slate-500">
                                Meetings grouped by {groupBy}
                            </p>
                        </div>

                        <select
                            aria-label="Meeting frequency grouping"
                            value={groupBy}
                            onChange={(event) => {
                                setLoading(true);
                                setGroupBy(event.target.value as GroupBy);
                            }}
                            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 outline-none focus:border-indigo-500"
                        >
                            <option value="day">Daily</option>
                            <option value="week">Weekly</option>
                            <option value="month">Monthly</option>
                        </select>
                    </div>

                    <div className="mt-7 h-[280px] w-full">
                        {chartData.length > 0 ? (
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart
                                    data={chartData}
                                    margin={{
                                        top: 10,
                                        right: 10,
                                        left: -18,
                                        bottom: 5,
                                    }}
                                >
                                    <CartesianGrid
                                        stroke="#e2e8f0"
                                        strokeDasharray="4 4"
                                        vertical={false}
                                    />

                                    <XAxis
                                        dataKey="bucketLabel"
                                        axisLine={false}
                                        tickLine={false}
                                        tick={{ fill: "#64748b", fontSize: 12 }}
                                        dy={10}
                                    />

                                    <YAxis
                                        allowDecimals={false}
                                        axisLine={false}
                                        tickLine={false}
                                        tick={{ fill: "#64748b", fontSize: 12 }}
                                    />

                                    <Tooltip
                                        cursor={{ fill: "#eef2ff" }}
                                        formatter={(value) => [
                                            `${value ?? 0} meetings`,
                                            "Meeting count",
                                        ]}
                                        labelFormatter={(label) =>
                                            `Period starting ${label}`
                                        }
                                        contentStyle={{
                                            borderRadius: 12,
                                            border: "1px solid #e2e8f0",
                                            boxShadow: "0 8px 25px rgba(15,23,42,0.08)",
                                        }}
                                    />

                                    <Bar
                                        dataKey="meeting_count"
                                        name="Meetings"
                                        fill="#4f46e5"
                                        radius={[7, 7, 0, 0]}
                                        maxBarSize={58}
                                    />
                                </BarChart>
                            </ResponsiveContainer>
                        ) : (
                            <div className="flex h-full items-center justify-center text-sm text-slate-400">
                                No meeting frequency data for this period.
                            </div>
                        )}
                    </div>

                    <p className="mt-2 text-xs text-slate-400">
                        Each bucket represents the selected day, week or month.
                    </p>
                </div>

                {/* Assignee workload */}
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                    <div className="flex items-center gap-3">
                        <div className="rounded-xl bg-amber-50 p-3 text-amber-600">
                            <Users size={20} />
                        </div>

                        <div>
                            <h2 className="text-lg font-bold text-slate-900">
                                Action-item workload
                            </h2>

                            <p className="text-sm text-slate-500">
                                By assignee
                            </p>
                        </div>
                    </div>

                    <div className="mt-8 space-y-7">
                        {actionItems.assignee_workload.length > 0 ? (
                            actionItems.assignee_workload.map((assignee) => {
                                const progress =
                                    (assignee.total / maxWorkload) * 100;

                                return (
                                    <div key={assignee.assignee_email ?? assignee.assignee_name}>
                                        <div className="flex items-center justify-between gap-3">
                                            <div className="min-w-0">
                                                <p className="truncate text-sm font-semibold text-slate-800">
                                                    {assignee.assignee_name || "Unassigned"}
                                                </p>

                                                <p className="mt-1 text-xs text-slate-500">
                                                    {assignee.open} open ·{" "}
                                                    {assignee.completed} completed
                                                </p>
                                            </div>

                                            <span className="shrink-0 text-xl font-bold text-slate-900">
                                                {assignee.total}
                                            </span>
                                        </div>

                                        <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
                                            <div
                                                className="h-full rounded-full bg-indigo-500 transition-all"
                                                style={{ width: `${progress}%` }}
                                            />
                                        </div>
                                    </div>
                                );
                            })
                        ) : (
                            <p className="text-sm text-slate-400">
                                No assignee workload data available.
                            </p>
                        )}
                    </div>

                    <div className="mt-8 rounded-xl bg-slate-50 p-4">
                        <div className="flex justify-between text-sm">
                            <span className="text-slate-500">Total action items</span>
                            <strong>{actionItems.total}</strong>
                        </div>

                        <div className="mt-3 flex justify-between text-sm">
                            <span className="text-slate-500">Overdue</span>
                            <strong className="text-red-600">
                                {actionItems.overdue}
                            </strong>
                        </div>
                    </div>
                </div>
            </section>

            {/* Operational summary */}
            <section className="grid gap-6 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                    <h2 className="text-lg font-bold text-slate-900">
                        Meeting status
                    </h2>

                    <div className="mt-6 grid grid-cols-2 gap-4">
                        {[
                            {
                                label: "Past",
                                value: overview.past_meetings,
                            },
                            {
                                label: "Upcoming",
                                value: overview.upcoming_meetings,
                            },
                            {
                                label: "Ongoing",
                                value: overview.ongoing_meetings,
                            },
                            {
                                label: "Cancelled",
                                value: overview.cancelled_meetings,
                            },
                        ].map((item) => (
                            <div
                                key={item.label}
                                className="rounded-xl bg-slate-50 p-4"
                            >
                                <p className="text-sm text-slate-500">
                                    {item.label}
                                </p>
                                <p className="mt-2 text-2xl font-bold text-slate-900">
                                    {item.value}
                                </p>
                            </div>
                        ))}
                    </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                    <h2 className="text-lg font-bold text-slate-900">
                        Transcript processing
                    </h2>

                    <p className="mt-1 text-sm text-slate-500">
                        Current processing status
                    </p>

                    <div className="mt-7 space-y-5">
                        {[
                            {
                                label: "Completed",
                                value: overview.completed_transcripts,
                                color: "bg-emerald-500",
                            },
                            {
                                label: "Processing",
                                value: overview.processing_transcripts,
                                color: "bg-blue-500",
                            },
                            {
                                label: "Failed",
                                value: overview.failed_transcripts,
                                color: "bg-red-500",
                            },
                            {
                                label: "Other",
                                value: overview.other_transcripts,
                                color: "bg-slate-400",
                            },
                        ].map((item) => {
                            const percentage =
                                overview.total_transcripts > 0
                                    ? (item.value / overview.total_transcripts) * 100
                                    : 0;

                            return (
                                <div key={item.label}>
                                    <div className="mb-2 flex items-center justify-between text-sm">
                                        <span className="font-medium text-slate-600">
                                            {item.label}
                                        </span>
                                        <strong className="text-slate-900">
                                            {item.value}
                                        </strong>
                                    </div>

                                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                                        <div
                                            className={`h-full rounded-full ${item.color}`}
                                            style={{ width: `${percentage}%` }}
                                        />
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            </section>
        </div>
    );
}