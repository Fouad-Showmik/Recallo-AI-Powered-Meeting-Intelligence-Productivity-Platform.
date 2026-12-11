
import { useState } from "react";
import {
    UserRound,
    Globe2,
    CalendarDays,
    Save,
    CheckCircle2,
    ExternalLink,
    LoaderCircle,
} from "lucide-react";

import { useAuth } from "../hooks/useAuth";
import { updateCurrentUser } from "../api/auth";
import { API_BASE_URL } from "../api/client";
import type { AuthUser } from "../types/api";

const TIMEZONE_OPTIONS = [
    { value: "Asia/Dhaka", label: "Bangladesh — Dhaka (UTC+6)" },
    { value: "Asia/Kolkata", label: "India — Kolkata (UTC+5:30)" },
    { value: "Asia/Kathmandu", label: "Nepal — Kathmandu (UTC+5:45)" },
    { value: "Asia/Karachi", label: "Pakistan — Karachi (UTC+5)" },
    { value: "Asia/Dubai", label: "UAE — Dubai (UTC+4)" },
    { value: "Asia/Riyadh", label: "Saudi Arabia — Riyadh (UTC+3)" },
    { value: "Asia/Singapore", label: "Singapore (UTC+8)" },
    { value: "Asia/Tokyo", label: "Japan — Tokyo (UTC+9)" },
    { value: "Australia/Sydney", label: "Australia — Sydney" },
    { value: "Europe/London", label: "United Kingdom — London" },
    { value: "Europe/Paris", label: "Central Europe — Paris" },
    { value: "Europe/Berlin", label: "Germany — Berlin" },
    { value: "America/Toronto", label: "Canada — Toronto" },
    { value: "America/New_York", label: "United States — New York" },
    { value: "America/Chicago", label: "United States — Chicago" },
    { value: "America/Denver", label: "United States — Denver" },
    { value: "America/Los_Angeles", label: "United States — Los Angeles" },
    { value: "America/Sao_Paulo", label: "Brazil — São Paulo" },
    { value: "UTC", label: "UTC" },
];

export default function SettingsPage() {
    const { user, refreshUser } = useAuth();

    if (!user) {
        return (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                Loading settings...
            </div>
        );
    }

    return (
        <SettingsForm
            key={user.id}
            user={user}
            refreshUser={refreshUser}
        />
    );
}

function SettingsForm({
    user,
    refreshUser,
}: {
    user: AuthUser;
    refreshUser: () => Promise<void>;
}) {
    const [displayName, setDisplayName] = useState(user.display_name ?? "");
    const [timezone, setTimezone] = useState(user.timezone);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [success, setSuccess] = useState<string | null>(null);

    async function handleSubmit(
        event: React.FormEvent<HTMLFormElement>,
    ) {
        event.preventDefault();

        setSaving(true);
        setError(null);
        setSuccess(null);

        try {
            await updateCurrentUser({
                display_name: displayName.trim() || null,
                timezone: timezone.trim(),
            });

            await refreshUser();

            setSuccess("Your settings have been updated.");
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to update settings.",
            );
        } finally {
            setSaving(false);
        }
    }

    return (
        <div className="mx-auto max-w-4xl space-y-8">
            <div>
                <p className="text-sm font-semibold uppercase tracking-wider text-indigo-600">
                    Your workspace
                </p>

                <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
                    Settings
                </h1>

                <p className="mt-2 text-sm text-slate-500">
                    Manage your account and calendar connection.
                </p>
            </div>

            {error && (
                <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                    {error}
                </div>
            )}

            {success && (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">
                    <CheckCircle2 size={18} />
                    {success}
                </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-6">
                <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                    <div className="mb-6 flex items-center gap-3">
                        <div className="rounded-xl bg-indigo-50 p-3 text-indigo-600">
                            <UserRound size={21} />
                        </div>

                        <div>
                            <h2 className="font-semibold text-slate-900">
                                Profile information
                            </h2>
                            <p className="text-sm text-slate-500">
                                Your Recallo account details.
                            </p>
                        </div>
                    </div>

                    <div className="space-y-5">
                        <div>
                            <label
                                htmlFor="displayName"
                                className="mb-2 block text-sm font-medium text-slate-700"
                            >
                                Display name
                            </label>

                            <input
                                id="displayName"
                                type="text"
                                maxLength={150}
                                value={displayName}
                                onChange={(event) =>
                                    setDisplayName(event.target.value)
                                }
                                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                                placeholder="Your name"
                            />
                        </div>

                        <div>
                            <label
                                htmlFor="email"
                                className="mb-2 block text-sm font-medium text-slate-700"
                            >
                                Email address
                            </label>

                            <input
                                id="email"
                                type="email"
                                value={user?.email ?? ""}
                                disabled
                                className="w-full cursor-not-allowed rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-500"
                            />

                            <p className="mt-2 text-xs text-slate-400">
                                Your Google account email cannot be changed here.
                            </p>
                        </div>
                    </div>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                    <div className="mb-6 flex items-center gap-3">
                        <div className="rounded-xl bg-blue-50 p-3 text-blue-600">
                            <Globe2 size={21} />
                        </div>

                        <div>
                            <h2 className="font-semibold text-slate-900">
                                Regional preferences
                            </h2>
                            <p className="text-sm text-slate-500">
                                Configure your workspace timezone.
                            </p>
                        </div>
                    </div>

                    <div>
                        <label
                            htmlFor="timezone"
                            className="mb-2 block text-sm font-medium text-slate-700"
                        >
                            Timezone
                        </label>

                        <select
                            id="timezone"
                            required
                            value={timezone}
                            onChange={(event) => setTimezone(event.target.value)}
                            className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                        >
                            {!TIMEZONE_OPTIONS.some((option) => option.value === timezone) && timezone && (
                                <option value={timezone}>{timezone} (current setting)</option>
                            )}
                            {TIMEZONE_OPTIONS.map((option) => (
                                <option key={option.value} value={option.value}>
                                    {option.label}
                                </option>
                            ))}
                        </select>

                        <p className="mt-2 text-xs text-slate-400">
                            This timezone is used for meeting schedules and availability.
                        </p>
                    </div>
                </section>

                <div className="flex justify-end">
                    <button
                        type="submit"
                        disabled={saving || !user}
                        className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                        {saving ? (
                            <LoaderCircle size={17} className="animate-spin" />
                        ) : (
                            <Save size={17} />
                        )}

                        {saving ? "Saving..." : "Save changes"}
                    </button>
                </div>
            </form>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="mb-5 flex items-center gap-3">
                    <div className="rounded-xl bg-emerald-50 p-3 text-emerald-600">
                        <CalendarDays size={21} />
                    </div>

                    <div>
                        <h2 className="font-semibold text-slate-900">
                            Google Calendar
                        </h2>
                        <p className="text-sm text-slate-500">
                            Manage your calendar integration.
                        </p>
                    </div>
                </div>

                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                    <div>
                        <div className="flex items-center gap-2">
                            <span
                                className={`h-2.5 w-2.5 rounded-full ${
                                    user?.calendar_connected
                                        ? "bg-emerald-500"
                                        : "bg-amber-500"
                                }`}
                            />

                            <span className="text-sm font-medium text-slate-800">
                                {user?.calendar_connected
                                    ? "Calendar connected"
                                    : "Calendar not connected"}
                            </span>
                        </div>

                        <p className="mt-2 text-xs text-slate-500">
                            {user?.calendar_connected
                                ? "Your Google Calendar connection is active."
                                : "Connect Google Calendar to use scheduling features."}
                        </p>
                    </div>

                    <a
                        href={`${API_BASE_URL}/auth/google/login`}
                        className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
                    >
                        {user?.calendar_connected
                            ? "Reconnect"
                            : "Connect calendar"}

                        <ExternalLink size={15} />
                    </a>
                </div>
            </section>
        </div>
    );
}
