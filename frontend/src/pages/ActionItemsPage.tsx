import { useEffect, useMemo, useState } from "react";
import {
    CalendarDays,
    CheckCircle2,
    CircleDashed,
    Clock3,
    ListChecks,
    Pencil,
    Search,
    X,
} from "lucide-react";

import { listActionItems, updateActionItem } from "../api/actionItems";
import type { ActionItem, ActionItemStatus } from "../api/actionItems";

const STATUS_LABELS: Record<ActionItemStatus, string> = {
    open: "Open",
    in_progress: "In progress",
    completed: "Completed",
    cancelled: "Cancelled",
};

function formatDate(value: string | null): string {
    if (!value) return "No deadline";
    return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(new Date(`${value}T12:00:00`));
}

function isOverdue(item: ActionItem): boolean {
    const now = new Date();
    const today = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, "0"),
        String(now.getDate()).padStart(2, "0"),
    ].join("-");

    return Boolean(
        item.due_date
        && item.due_date < today
        && item.status !== "completed"
        && item.status !== "cancelled",
    );
}

export default function ActionItemsPage() {
    const [items, setItems] = useState<ActionItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState<"all" | ActionItemStatus>("all");
    const [editing, setEditing] = useState<ActionItem | null>(null);
    const [description, setDescription] = useState("");
    const [assigneeName, setAssigneeName] = useState("");
    const [assigneeEmail, setAssigneeEmail] = useState("");
    const [dueDate, setDueDate] = useState("");

    useEffect(() => {
        let active = true;

        listActionItems()
            .then((response) => {
                if (!active) return;
                setItems(response.items);
                setError(null);
            })
            .catch((err: unknown) => {
                if (!active) return;
                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load action items.",
                );
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        return () => {
            active = false;
        };
    }, []);

    const filteredItems = useMemo(() => {
        const term = search.trim().toLowerCase();
        return items.filter((item) => {
            const matchesSearch = !term || `${item.description} ${item.meeting_title} ${item.assignee_name ?? ""} ${item.assignee_email ?? ""}`.toLowerCase().includes(term);
            return matchesSearch && (statusFilter === "all" || item.status === statusFilter);
        });
    }, [items, search, statusFilter]);

    const counts = useMemo(() => ({
        open: items.filter((item) => item.status === "open").length,
        in_progress: items.filter((item) => item.status === "in_progress").length,
        completed: items.filter((item) => item.status === "completed").length,
        overdue: items.filter(isOverdue).length,
    }), [items]);

    async function changeStatus(item: ActionItem, status: ActionItemStatus) {
        try {
            const updated = await updateActionItem(item.id, { status });
            setItems((current) => current.map((existing) => existing.id === updated.id ? updated : existing));
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to update task status.");
        }
    }

    function openEditor(item: ActionItem) {
        setEditing(item);
        setDescription(item.description);
        setAssigneeName(item.assignee_name ?? "");
        setAssigneeEmail(item.assignee_email ?? "");
        setDueDate(item.due_date ?? "");
    }

    async function saveEdit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!editing) return;
        setSaving(true);
        try {
            const updated = await updateActionItem(editing.id, {
                description: description.trim(),
                assignee_name: assigneeName.trim() || null,
                assignee_email: assigneeEmail.trim() || null,
                due_date: dueDate || null,
            });
            setItems((current) => current.map((item) => item.id === updated.id ? updated : item));
            setEditing(null);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to save action item.");
        } finally {
            setSaving(false);
        }
    }

    return (
        <div className="space-y-7">
            <section>
                <p className="text-sm font-semibold text-indigo-600">INTELLIGENCE</p>
                <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">Action Items</h1>
                <p className="mt-2 text-sm text-slate-500">Review and manage the follow-up work extracted from your meetings.</p>
            </section>

            {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

            <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {[
                    { label: "Open", value: counts.open, icon: CircleDashed, style: "bg-amber-50 text-amber-700" },
                    { label: "In progress", value: counts.in_progress, icon: Clock3, style: "bg-blue-50 text-blue-700" },
                    { label: "Completed", value: counts.completed, icon: CheckCircle2, style: "bg-emerald-50 text-emerald-700" },
                    { label: "Overdue", value: counts.overdue, icon: CalendarDays, style: "bg-red-50 text-red-700" },
                ].map((metric) => {
                    const Icon = metric.icon;
                    return <div key={metric.label} className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div><p className="text-sm text-slate-500">{metric.label}</p><p className="mt-2 text-3xl font-bold text-slate-900">{metric.value}</p></div><div className={`rounded-xl p-3 ${metric.style}`}><Icon size={21} /></div></div>;
                })}
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-col gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div><h2 className="text-lg font-bold text-slate-900">All action items</h2><p className="mt-1 text-sm text-slate-500">{items.length} tasks extracted from your meeting transcripts</p></div>
                    <div className="flex flex-col gap-2 sm:flex-row">
                        <div className="relative"><Search size={17} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search tasks or meetings" className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-indigo-500 sm:w-64" /></div>
                        <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as "all" | ActionItemStatus)} className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-slate-700 outline-none focus:border-indigo-500"><option value="all">All statuses</option>{Object.entries(STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
                    </div>
                </div>

                {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading action items...</div> : filteredItems.length === 0 ? (
                    <div className="flex flex-col items-center px-6 py-14 text-center"><div className="rounded-2xl bg-indigo-50 p-4 text-indigo-600"><ListChecks size={28} /></div><h3 className="mt-4 font-semibold text-slate-900">{items.length === 0 ? "No action items yet" : "No matching tasks"}</h3><p className="mt-1 max-w-md text-sm text-slate-500">{items.length === 0 ? "Action items will appear here after ReCallo processes a meeting transcript." : "Try changing the search or status filter."}</p></div>
                ) : (
                    <div className="divide-y divide-slate-100">
                        {filteredItems.map((item) => (
                            <article key={item.id} className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center">
                                <div className="min-w-0 flex-1">
                                    <p className="font-semibold leading-6 text-slate-900">{item.description}</p>
                                    <p className="mt-1 text-sm text-indigo-700">{item.meeting_title}</p>
                                    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                                        <span>{item.assignee_name || "Unassigned"}{item.assignee_email ? ` · ${item.assignee_email}` : ""}</span>
                                        <span className={isOverdue(item) ? "font-semibold text-red-600" : ""}>{isOverdue(item) ? "Overdue · " : "Due · "}{formatDate(item.due_date)}</span>
                                    </div>
                                </div>
                                <div className="flex flex-wrap items-center gap-2">
                                    <select aria-label={`Status for ${item.description}`} value={item.status} onChange={(event) => void changeStatus(item, event.target.value as ActionItemStatus)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none focus:border-indigo-500">{Object.entries(STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
                                    <button type="button" onClick={() => openEditor(item)} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"><Pencil size={15} /> Edit</button>
                                </div>
                            </article>
                        ))}
                    </div>
                )}
            </section>

            {editing && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) setEditing(null); }}>
                    <form onSubmit={(event) => void saveEdit(event)} className="w-full max-w-xl space-y-4 rounded-2xl bg-white p-6 shadow-2xl">
                        <div className="flex items-start justify-between"><div><h2 className="text-xl font-bold text-slate-900">Edit action item</h2><p className="mt-1 text-sm text-slate-500">Update the task, owner or deadline.</p></div><button type="button" onClick={() => setEditing(null)} aria-label="Close editor" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"><X size={18} /></button></div>
                        <label className="block"><span className="text-sm font-medium text-slate-700">Task</span><textarea required rows={3} value={description} onChange={(event) => setDescription(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500" /></label>
                        <div className="grid gap-4 sm:grid-cols-2"><label className="block"><span className="text-sm font-medium text-slate-700">Assignee name</span><input value={assigneeName} onChange={(event) => setAssigneeName(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500" /></label><label className="block"><span className="text-sm font-medium text-slate-700">Assignee email</span><input type="email" value={assigneeEmail} onChange={(event) => setAssigneeEmail(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500" /></label></div>
                        <label className="block"><span className="text-sm font-medium text-slate-700">Deadline</span><input type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500" /></label>
                        <div className="flex justify-end gap-2 pt-2"><button type="button" onClick={() => setEditing(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50">Cancel</button><button disabled={saving} type="submit" className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60">{saving ? "Saving..." : "Save changes"}</button></div>
                    </form>
                </div>
            )}
        </div>
    );
}
