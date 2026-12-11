
import { useEffect, useMemo, useState } from "react";

import {
    CalendarDays,
    Clock,
    Plus,
    RefreshCw,
    Search,
    Users,
    Video,
    X,
    Trash2,
    CheckCircle2,
    AlertCircle,
} from "lucide-react";

import { useAuth } from "../hooks/useAuth";

import {
    cancelMeeting,
    createCalendarMeeting,
    getMeetingAvailability,
    listMeetings,
    syncMeetingRSVPs,
} from "../api/meetings";

import type {
    AvailableSlot,
    Meeting,
    MeetingStatus,
} from "../types/api";
import { listParticipantGroups, listParticipants } from "../api/participants";
import type { ParticipantDirectoryItem, ParticipantGroup } from "../api/participants";

function getDefaultMeetingTimes() {
    const start = new Date();

    start.setHours(start.getHours() + 1);
    start.setSeconds(0, 0);

    start.setMinutes(
        Math.ceil(start.getMinutes() / 15) * 15,
    );

    const end = new Date(
        start.getTime() + 30 * 60 * 1000,
    );

    return {
        startAt: toDateTimeLocal(start),
        endAt: toDateTimeLocal(end),
    };
}

function getToday(): string {
    const today = new Date();
    const pad = (value: number) => String(value).padStart(2, "0");
    return `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`;
}

function toDateTimeLocal(value: Date): string {
    const pad = (number: number) =>
        String(number).padStart(2, "0");

    return [
        value.getFullYear(),
        "-",
        pad(value.getMonth() + 1),
        "-",
        pad(value.getDate()),
        "T",
        pad(value.getHours()),
        ":",
        pad(value.getMinutes()),
    ].join("");
}

function formatMeetingDate(
    value: string,
    timezone: string,
): string {
    return new Intl.DateTimeFormat("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: timezone,
    }).format(new Date(value));
}

function getStatusStyle(status: MeetingStatus): string {
    switch (status) {
        case "scheduled":
            return "bg-emerald-50 text-emerald-700";

        case "completed":
            return "bg-blue-50 text-blue-700";

        case "cancelled":
            return "bg-red-50 text-red-700";

        default:
            return "bg-slate-100 text-slate-600";
    }
}

function getRsvpLabel(status: Meeting["attendees"][number]["rsvp_status"]): string {
    switch (status) {
        case "needsAction":
            return "No RSVP response";
        case "accepted":
            return "Accepted";
        case "declined":
            return "Declined";
        case "tentative":
            return "Tentative";
        default:
            return status;
    }
}

function getRsvpStyle(status: Meeting["attendees"][number]["rsvp_status"]): string {
    switch (status) {
        case "accepted":
            return "border-emerald-200 bg-emerald-50 text-emerald-700";
        case "declined":
            return "border-red-200 bg-red-50 text-red-700";
        case "tentative":
            return "border-amber-200 bg-amber-50 text-amber-700";
        case "needsAction":
            return "border-slate-300 bg-slate-50 text-slate-600";
        default:
            return "border-slate-200 bg-slate-50 text-slate-600";
    }
}

function parseAttendeeEmails(
    value: string,
    participants: ParticipantDirectoryItem[],
    selectedEmails: string[] = [],
    groups: ParticipantGroup[] = [],
    selectedGroupIds: string[] = [],
) {
    // Use a Map so manually entered addresses, selected individuals and
    // overlapping groups never create duplicate meeting invitees.
    const attendees = new Map<string, string | undefined>();

    const addAttendee = (email: string, displayName?: string | null) => {
        const normalizedEmail = email.trim().toLowerCase();
        if (normalizedEmail && !attendees.has(normalizedEmail)) {
            attendees.set(normalizedEmail, displayName || undefined);
        }
    };

    const individualEmails = [
        ...value.split(/[,;\n]+/),
        ...selectedEmails,
    ];

    for (const email of individualEmails) {
        const normalizedEmail = email.trim().toLowerCase();
        if (!normalizedEmail) continue;

        const savedParticipant = participants.find(
            (participant) => participant.email.toLowerCase() === normalizedEmail,
        );

        addAttendee(normalizedEmail, savedParticipant?.display_name);
    }

    for (const group of groups) {
        if (!selectedGroupIds.includes(group.id)) continue;

        for (const participant of group.participants) {
            addAttendee(participant.email, participant.display_name);
        }
    }

    return [...attendees.entries()].map(([email, display_name]) => ({
        email,
        display_name,
    }));
}


export default function MeetingsPage() {
    const { user } = useAuth();

    const timezone = user?.timezone || "Asia/Dhaka";

    const [meetings, setMeetings] = useState<Meeting[]>([]);

    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);

    const [error, setError] = useState<string | null>(null);
    const [success, setSuccess] = useState<string | null>(null);

    const [search, setSearch] = useState("");

    const [statusFilter, setStatusFilter] = useState<
        "all" | MeetingStatus
    >("all");

    const [showCreateForm, setShowCreateForm] = useState(false);

    const [creating, setCreating] = useState(false);

    const [title, setTitle] = useState("");
    const [description, setDescription] = useState("");

    const [startAt, setStartAt] = useState("");
    const [endAt, setEndAt] = useState("");

    const [attendeeEmails, setAttendeeEmails] = useState("");
    const [savedParticipants, setSavedParticipants] = useState<ParticipantDirectoryItem[]>([]);
    const [selectedParticipantEmails, setSelectedParticipantEmails] = useState<string[]>([]);
    const [participantDropdownOpen, setParticipantDropdownOpen] = useState(false);
    const [savedGroups, setSavedGroups] = useState<ParticipantGroup[]>([]);
    const [selectedGroupIds, setSelectedGroupIds] = useState<string[]>([]);

    const [slotDate, setSlotDate] = useState(getToday());
    const [slotDuration, setSlotDuration] = useState(30);

    const [slots, setSlots] = useState<AvailableSlot[]>([]);
    const [findingSlots, setFindingSlots] = useState(false);

    const [busyMeetingId, setBusyMeetingId] = useState<string | null>(
        null,
    );


    async function refreshMeetings() {
        setRefreshing(true);
        setError(null);

        try {
            const response = await listMeetings();

            setMeetings(response.items);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load meetings.",
            );
        } finally {
            setRefreshing(false);
            setLoading(false);
        }
    }


    useEffect(() => {
        let active = true;

        listMeetings()
            .then((response) => {
                if (active) {
                    setMeetings(response.items);
                }
            })
            .catch((err: unknown) => {
                if (active) {
                    setError(
                        err instanceof Error
                            ? err.message
                            : "Unable to load meetings.",
                    );
                }
            })
            .finally(() => {
                if (active) {
                    setLoading(false);
                }
            });

        return () => {
            active = false;
        };
    }, []);

    useEffect(() => {
        let active = true;

        listParticipants()
            .then((response) => {
                if (active) setSavedParticipants(response.items);
            })
            .catch(() => {
                // Meeting creation remains available when the directory is empty
                // or temporarily unavailable.
            });

        listParticipantGroups()
            .then((groups) => {
                if (active) setSavedGroups(groups);
            })
            .catch(() => {
                // Individual participant invitations remain available if groups
                // cannot be loaded.
            });

        return () => {
            active = false;
        };
    }, []);


    const filteredMeetings = useMemo(() => {
        return meetings.filter((meeting) => {
            const matchesStatus =
                statusFilter === "all" ||
                meeting.status === statusFilter;

            const query = search.toLowerCase();

            const matchesSearch =
                meeting.title.toLowerCase().includes(query) ||
                (meeting.description || "")
                    .toLowerCase()
                    .includes(query) ||
                meeting.attendees.some((attendee) =>
                    attendee.email.toLowerCase().includes(query),
                );

            return matchesStatus && matchesSearch;
        });
    }, [meetings, search, statusFilter]);


    const upcomingCount = meetings.filter(
        (meeting) =>
            meeting.status === "scheduled" &&
            new Date(meeting.start_at) >= new Date(),
    ).length;

    const completedCount = meetings.filter(
        (meeting) => meeting.status === "completed",
    ).length;

    const cancelledCount = meetings.filter(
        (meeting) => meeting.status === "cancelled",
    ).length;


    async function handleFindSlots() {
        setError(null);
        setSuccess(null);
        setFindingSlots(true);

        try {
            const rangeStart = new Date(`${slotDate}T09:00:00`);
            const rangeEnd = new Date(`${slotDate}T17:00:00`);

            const response = await getMeetingAvailability({
                start_at: rangeStart.toISOString(),
                end_at: rangeEnd.toISOString(),
                timezone,
                meeting_duration_minutes: slotDuration,
                slot_interval_minutes: 30,
            });

            setSlots(response.slots);

            if (response.slots.length === 0) {
                setSuccess(
                    "No available slots found for this date.",
                );
            }
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to find available slots.",
            );
        } finally {
            setFindingSlots(false);
        }
    }


    function selectSlot(slot: AvailableSlot) {
        setStartAt(
            toDateTimeLocal(new Date(slot.start_at)),
        );

        setEndAt(
            toDateTimeLocal(new Date(slot.end_at)),
        );

        setSlots([]);

        setSuccess("Available meeting slot selected.");
    }


    async function handleCreateMeeting(
        event: React.FormEvent<HTMLFormElement>,
    ) {
        event.preventDefault();

        setError(null);
        setSuccess(null);

        if (!title.trim()) {
            setError("Meeting title is required.");
            return;
        }

        const start = new Date(startAt);
        const end = new Date(endAt);

        if (
            Number.isNaN(start.getTime()) ||
            Number.isNaN(end.getTime()) ||
            end <= start
        ) {
            setError(
                "Please provide a valid meeting start and end time.",
            );
            return;
        }

        setCreating(true);

        try {
            const response = await createCalendarMeeting({
                title: title.trim(),
                description: description.trim() || null,
                start_at: start.toISOString(),
                end_at: end.toISOString(),
                timezone,
                attendees: parseAttendeeEmails(
                    attendeeEmails,
                    savedParticipants,
                    selectedParticipantEmails,
                    savedGroups,
                    selectedGroupIds,
                ),
                user_approved: true,
            });

            setSuccess(
                `Meeting "${response.title}" created successfully.`,
            );

            setTitle("");
            setDescription("");
            setAttendeeEmails("");
            setSelectedParticipantEmails([]);
            setSelectedGroupIds([]);
            setParticipantDropdownOpen(false);
            setShowCreateForm(false);
            setSlots([]);

            await refreshMeetings();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to create meeting.",
            );
        } finally {
            setCreating(false);
        }
    }


    async function handleCancelMeeting(meetingId: string) {
        const confirmed = window.confirm(
            "Are you sure you want to cancel this meeting?",
        );

        if (!confirmed) return;

        setError(null);
        setSuccess(null);
        setBusyMeetingId(meetingId);

        try {
            await cancelMeeting(meetingId);

            setSuccess("Meeting cancelled successfully.");

            await refreshMeetings();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to cancel meeting.",
            );
        } finally {
            setBusyMeetingId(null);
        }
    }


    async function handleSyncRSVP(eventId: string) {
        setError(null);
        setSuccess(null);
        setBusyMeetingId(eventId);

        try {
            const response = await syncMeetingRSVPs(eventId);

            setSuccess(
                `${response.updated_count} attendee responses synchronized.`,
            );

            await refreshMeetings();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to synchronize attendee responses.",
            );
        } finally {
            setBusyMeetingId(null);
        }
    }


    return (
        <div className="space-y-7">

            {/* Page heading */}

            <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">

                <div>
                    <p className="text-sm font-semibold text-indigo-600">
                        WORKSPACE
                    </p>

                    <h1 className="mt-2 text-3xl font-bold text-slate-900">
                        Meetings
                    </h1>

                    <p className="mt-2 text-sm text-slate-500">
                        Schedule and manage your meetings.
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                        Invitee responses are synced from Google Calendar. Use “Refresh responses” to check for updates.
                    </p>
                </div>

                <div className="flex gap-3">

                    <button
                        type="button"
                        onClick={() => void refreshMeetings()}
                        disabled={refreshing}
                        className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                    >
                        <RefreshCw
                            size={17}
                            className={refreshing ? "animate-spin" : ""}
                        />

                        Refresh
                    </button>

                    <button
                        type="button"
                        onClick={() => {
                            const openingForm = !showCreateForm;

                            setShowCreateForm(openingForm);
                            setError(null);
                            setSuccess(null);

                            if (openingForm) {
                                const defaults = getDefaultMeetingTimes();

                                setStartAt(defaults.startAt);
                                setEndAt(defaults.endAt);
                            }
                        }}
                        className="flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
                    >
                        <Plus size={18} />

                        Create meeting
                    </button>

                </div>
            </section>


            {/* Notifications */}

            {error && (
                <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                    <AlertCircle size={19} className="shrink-0" />
                    {error}
                </div>
            )}

            {success && (
                <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">
                    <CheckCircle2 size={19} className="shrink-0" />
                    {success}
                </div>
            )}


            {/* Summary cards */}

            <section className="grid gap-4 sm:grid-cols-3">

                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <div className="flex items-center gap-3">
                        <CalendarDays className="text-indigo-600" size={22} />
                        <p className="text-sm text-slate-500">
                            Upcoming meetings
                        </p>
                    </div>

                    <p className="mt-4 text-3xl font-bold text-slate-900">
                        {upcomingCount}
                    </p>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <div className="flex items-center gap-3">
                        <CheckCircle2 className="text-emerald-600" size={22} />
                        <p className="text-sm text-slate-500">
                            Completed meetings
                        </p>
                    </div>

                    <p className="mt-4 text-3xl font-bold text-slate-900">
                        {completedCount}
                    </p>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <div className="flex items-center gap-3">
                        <X className="text-red-600" size={22} />
                        <p className="text-sm text-slate-500">
                            Cancelled meetings
                        </p>
                    </div>

                    <p className="mt-4 text-3xl font-bold text-slate-900">
                        {cancelledCount}
                    </p>
                </div>

            </section>


            {/* Create meeting form */}

            {showCreateForm && (

                <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">

                    <div className="mb-6 flex items-center justify-between">

                        <div>
                            <h2 className="text-xl font-bold text-slate-900">
                                Schedule a meeting
                            </h2>

                            <p className="mt-1 text-sm text-slate-500">
                                Create a Google Calendar event.
                            </p>
                        </div>

                        <button
                            type="button"
                            onClick={() => setShowCreateForm(false)}
                            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"
                        >
                            <X size={20} />
                        </button>

                    </div>


                    {/* Availability search */}

                    <div className="mb-6 rounded-xl bg-indigo-50 p-4">

                        <h3 className="font-semibold text-indigo-900">
                            Find available time
                        </h3>

                        <p className="mt-1 text-sm text-indigo-700">
                            Check your Google Calendar before scheduling.
                        </p>

                        <div className="mt-4 grid gap-3 sm:grid-cols-3">

                            <input
                                type="date"
                                value={slotDate}
                                min={getToday()}
                                onChange={(event) => setSlotDate(event.target.value)}
                                className="rounded-lg border border-indigo-200 bg-white px-3 py-2 text-sm"
                            />

                            <select
                                value={slotDuration}
                                onChange={(event) =>
                                    setSlotDuration(Number(event.target.value))
                                }
                                className="rounded-lg border border-indigo-200 bg-white px-3 py-2 text-sm"
                            >
                                <option value={30}>30 minutes</option>
                                <option value={45}>45 minutes</option>
                                <option value={60}>1 hour</option>
                                <option value={90}>1.5 hours</option>
                            </select>

                            <button
                                type="button"
                                onClick={() => void handleFindSlots()}
                                disabled={findingSlots}
                                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                            >
                                {findingSlots
                                    ? "Checking..."
                                    : "Find available slots"}
                            </button>

                        </div>


                        {slots.length > 0 && (

                            <div className="mt-4 space-y-2">

                                <p className="text-sm font-semibold text-indigo-900">
                                    Available slots
                                </p>

                                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">

                                    {slots.map((slot, index) => (

                                        <button
                                            type="button"
                                            key={`${slot.start_at}-${index}`}
                                            onClick={() => selectSlot(slot)}
                                            className="rounded-lg border border-indigo-200 bg-white p-3 text-left text-sm text-slate-700 hover:border-indigo-500 hover:bg-indigo-100"
                                        >
                                            <Clock
                                                size={16}
                                                className="mb-2 text-indigo-600"
                                            />

                                            {formatMeetingDate(
                                                slot.start_at,
                                                slot.timezone,
                                            )}
                                        </button>

                                    ))}

                                </div>

                            </div>
                        )}

                    </div>


                    {/* Meeting form */}

                    <form
                        onSubmit={handleCreateMeeting}
                        className="space-y-5"
                    >

                        <div>
                            <label className="mb-2 block text-sm font-medium text-slate-700">
                                Meeting title *
                            </label>

                            <input
                                required
                                value={title}
                                onChange={(event) => setTitle(event.target.value)}
                                placeholder="e.g. Project planning"
                                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                            />
                        </div>


                        <div>
                            <label className="mb-2 block text-sm font-medium text-slate-700">
                                Description
                            </label>

                            <textarea
                                value={description}
                                onChange={(event) =>
                                    setDescription(event.target.value)
                                }
                                rows={3}
                                placeholder="Meeting agenda or additional information..."
                                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                            />
                        </div>


                        <div className="grid gap-4 sm:grid-cols-2">

                            <div>
                                <label className="mb-2 block text-sm font-medium text-slate-700">
                                    Start time *
                                </label>

                                <input
                                    type="datetime-local"
                                    required
                                    value={startAt}
                                    onChange={(event) => setStartAt(event.target.value)}
                                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm"
                                />
                            </div>

                            <div>
                                <label className="mb-2 block text-sm font-medium text-slate-700">
                                    End time *
                                </label>

                                <input
                                    type="datetime-local"
                                    required
                                    value={endAt}
                                    onChange={(event) => setEndAt(event.target.value)}
                                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm"
                                />
                            </div>

                        </div>


                        <div>
                            <label className="mb-2 block text-sm font-medium text-slate-700">
                                Attendee email addresses
                            </label>

                            <textarea
                                value={attendeeEmails}
                                onChange={(event) =>
                                    setAttendeeEmails(event.target.value)
                                }
                                rows={2}
                                placeholder="sarah@example.com, john@example.com"
                                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm"
                            />

                            <p className="mt-1 text-xs text-slate-400">
                                Separate multiple email addresses with commas.
                            </p>

                            {savedParticipants.length > 0 && (
                                <div className="relative mt-3 max-w-md">
                                    <label className="mb-2 block text-xs font-semibold text-slate-600">
                                        Add saved participants
                                    </label>
                                    <button
                                        type="button"
                                        aria-expanded={participantDropdownOpen}
                                        onClick={() => setParticipantDropdownOpen((open) => !open)}
                                        className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-left text-sm hover:bg-slate-50"
                                    >
                                        <span>
                                            {selectedParticipantEmails.length > 0
                                                ? `${selectedParticipantEmails.length} participant${selectedParticipantEmails.length === 1 ? "" : "s"} selected`
                                                : "Choose from your directory..."}
                                        </span>
                                        <span className="text-slate-400">{participantDropdownOpen ? "−" : "+"}</span>
                                    </button>
                                    {participantDropdownOpen && (
                                        <div className="absolute z-20 mt-2 max-h-56 w-full overflow-y-auto rounded-xl border border-slate-200 bg-white p-2 shadow-lg">
                                            {savedParticipants.map((participant) => (
                                                <label
                                                    key={participant.id}
                                                    className="flex cursor-pointer items-start gap-3 rounded-lg px-2 py-2 hover:bg-slate-50"
                                                >
                                                    <input
                                                        type="checkbox"
                                                        checked={selectedParticipantEmails.includes(participant.email)}
                                                        onChange={(event) => {
                                                            setSelectedParticipantEmails((current) =>
                                                                event.target.checked
                                                                    ? [...current, participant.email]
                                                                    : current.filter((email) => email !== participant.email),
                                                            );
                                                        }}
                                                        className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                                                    />
                                                    <span className="min-w-0">
                                                        <span className="block text-sm font-medium text-slate-800">{participant.display_name}</span>
                                                        <span className="block truncate text-xs text-slate-500">{participant.email}</span>
                                                    </span>
                                                </label>
                                            ))}
                                        </div>
                                    )}
                                    {selectedParticipantEmails.length > 0 && (
                                        <p className="mt-2 text-xs text-slate-500">
                                            Selected participants will be included when you create the meeting.
                                        </p>
                                    )}
                                </div>
                            )}

                            {savedGroups.length > 0 && (
                                <div className="mt-4 max-w-md rounded-xl border border-slate-200 p-3">
                                    <p className="mb-2 text-xs font-semibold text-slate-700">
                                        Add participants by group
                                    </p>
                                    <div className="grid gap-1 sm:grid-cols-2">
                                        {savedGroups.map((group) => {
                                            const memberCount = group.member_count ?? group.participants.length;

                                            return (
                                                <label
                                                    key={group.id}
                                                    className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-slate-50"
                                                >
                                                    <input
                                                        type="checkbox"
                                                        checked={selectedGroupIds.includes(group.id)}
                                                        onChange={(event) => {
                                                            setSelectedGroupIds((current) =>
                                                                event.target.checked
                                                                    ? [...current, group.id]
                                                                    : current.filter((id) => id !== group.id),
                                                            );
                                                        }}
                                                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                                                    />
                                                    <span className="min-w-0 flex-1">
                                                        <span className="block truncate font-medium text-slate-800">
                                                            {group.name}
                                                        </span>
                                                        <span className="block text-xs text-slate-500">
                                                            {memberCount} {memberCount === 1 ? "participant" : "participants"}
                                                        </span>
                                                    </span>
                                                </label>
                                            );
                                        })}
                                    </div>
                                    {selectedGroupIds.length > 0 && (
                                        <p className="mt-2 text-xs text-indigo-700">
                                            Selected group members will be invited. Duplicate email addresses across groups are included only once.
                                        </p>
                                    )}
                                </div>
                            )}
                        </div>


                        <div className="flex flex-wrap justify-end gap-3">

                            <button
                                type="button"
                                onClick={() => setShowCreateForm(false)}
                                className="rounded-xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-600 hover:bg-slate-50"
                            >
                                Cancel
                            </button>

                            <button
                                type="submit"
                                disabled={creating}
                                className="rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                            >
                                {creating
                                    ? "Creating meeting..."
                                    : "Create meeting & send invitations"}
                            </button>

                        </div>

                    </form>

                </section>

            )}


            {/* Meeting list */}

            <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">

                <div className="flex flex-col justify-between gap-4 border-b border-slate-200 p-5 sm:flex-row">

                    <div>
                        <h2 className="text-lg font-bold text-slate-900">
                            Your meetings
                        </h2>

                        <p className="mt-1 text-sm text-slate-500">
                            {filteredMeetings.length} meetings found
                        </p>
                    </div>

                    <div className="flex flex-col gap-3 sm:flex-row">

                        <div className="relative">
                            <Search
                                size={17}
                                className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                            />

                            <input
                                value={search}
                                onChange={(event) => setSearch(event.target.value)}
                                placeholder="Search meetings..."
                                className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm sm:w-56"
                            />
                        </div>

                        <select
                            value={statusFilter}
                            onChange={(event) =>
                                setStatusFilter(
                                    event.target.value as "all" | MeetingStatus,
                                )
                            }
                            className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
                        >
                            <option value="all">All meetings</option>
                            <option value="scheduled">Scheduled</option>
                            <option value="completed">Completed</option>
                            <option value="cancelled">Cancelled</option>
                        </select>

                    </div>

                </div>


                <div className="divide-y divide-slate-100">

                    {loading ? (

                        <div className="p-12 text-center text-sm text-slate-500">
                            Loading meetings...
                        </div>

                    ) : filteredMeetings.length === 0 ? (

                        <div className="p-12 text-center">

                            <CalendarDays
                                size={36}
                                className="mx-auto text-slate-300"
                            />

                            <h3 className="mt-4 font-semibold text-slate-800">
                                No meetings found
                            </h3>

                            <p className="mt-2 text-sm text-slate-500">
                                Create a meeting or change your filters.
                            </p>

                        </div>

                    ) : (

                        filteredMeetings.map((meeting) => (

                            <div
                                key={meeting.id}
                                className="p-5 transition hover:bg-slate-50"
                            >

                                <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">

                                    <div className="min-w-0 flex-1">

                                        <div className="flex flex-wrap items-center gap-3">

                                            <h3 className="text-base font-semibold text-slate-900">
                                                {meeting.title}
                                            </h3>

                                            <span
                                                className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${getStatusStyle(meeting.status)}`}
                                            >
                                                {meeting.status}
                                            </span>

                                        </div>

                                        {meeting.description && (
                                            <p className="mt-2 text-sm text-slate-500">
                                                {meeting.description}
                                            </p>
                                        )}

                                        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-500">

                                            <span className="flex items-center gap-2">
                                                <CalendarDays size={15} />

                                                {formatMeetingDate(
                                                    meeting.start_at,
                                                    meeting.timezone,
                                                )}
                                            </span>

                                            <span className="flex items-center gap-2">
                                                <Users size={15} />

                                                {meeting.attendees.length} attendees
                                            </span>

                                        </div>


                                        {meeting.attendees.length > 0 && (

                                            <div className="mt-3 flex flex-wrap gap-2">

                                                {meeting.attendees.map((attendee) => (

                                                    <span
                                                        key={attendee.email}
                                                        className="inline-flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700"
                                                    >
                                                        <span>{attendee.display_name || attendee.email}</span>
                                                        <span className={`rounded-full border px-2 py-0.5 font-medium ${getRsvpStyle(attendee.rsvp_status)}`}>
                                                            {getRsvpLabel(attendee.rsvp_status)}
                                                        </span>
                                                    </span>

                                                ))}

                                            </div>

                                        )}

                                    </div>


                                    <div className="flex flex-wrap items-center gap-2">

                                        {meeting.google_meet_url && meeting.status === "scheduled" && (
                                            <a
                                                href={meeting.google_meet_url}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="flex items-center gap-2 rounded-lg bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100"
                                            >
                                                <Video size={16} />
                                                Join meeting
                                            </a>
                                        )}


                                        {meeting.google_event_id &&
                                            meeting.status === "scheduled" && (

                                                <button
                                                    type="button"
                                                    disabled={busyMeetingId === meeting.google_event_id}
                                                    onClick={() =>
                                                        void handleSyncRSVP(
                                                            meeting.google_event_id!,
                                                        )
                                                    }
                                                    className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-50"
                                                    title="Refresh attendee responses from Google Calendar"
                                                >
                                                    <span className="inline-flex items-center gap-2">
                                                        <RefreshCw
                                                            size={14}
                                                            className={busyMeetingId === meeting.google_event_id ? "animate-spin" : ""}
                                                        />
                                                        Refresh responses
                                                    </span>
                                                </button>

                                            )}


                                        {meeting.status === "scheduled" && (

                                            <button
                                                type="button"
                                                disabled={busyMeetingId === meeting.id}
                                                onClick={() =>
                                                    void handleCancelMeeting(meeting.id)
                                                }
                                                title="Cancel meeting"
                                                className="rounded-lg p-2 text-red-500 hover:bg-red-50 disabled:opacity-50"
                                            >
                                                <Trash2 size={17} />
                                            </button>

                                        )}

                                    </div>

                                </div>

                            </div>

                        ))

                    )}

                </div>

            </section>

        </div>
    );
}
