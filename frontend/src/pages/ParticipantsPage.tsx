import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
    Download,
    FolderPlus,
    Mail,
    Pencil,
    Plus,
    RefreshCw,
    Search,
    Trash2,
    Upload,
    Users,
    X,
} from "lucide-react";
import { readSheet } from "read-excel-file/browser";

import {
    createParticipant,
    createParticipantGroup,
    deleteParticipant,
    deleteParticipantGroup,
    listParticipantGroups,
    listParticipants,
    renameParticipantGroup,
    updateParticipant,
    updateParticipantGroupMembers,
} from "../api/participants";
import type { ParticipantDirectoryItem, ParticipantGroup } from "../api/participants";

function formatDate(value: string): string {
    return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(new Date(value));
}

function csvCell(value: string): string {
    // Prevent spreadsheet formula execution when a CSV is opened in Excel.
    const safeValue = /^[\s]*[=+@-]/.test(value) ? `'${value}` : value;
    return `"${safeValue.replace(/"/g, '""')}"`;
}

function normalizeHeader(value: unknown): string {
    return String(value ?? "")
        .replace(/^\uFEFF/, "")
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, " ")
        .trim()
        .replace(/\s+/g, " ");
}

const NAME_HEADER_ALIASES = [
    "name",
    "full name",
    "display name",
    "participant name",
    "attendee name",
    "contact name",
];

const EMAIL_HEADER_ALIASES = [
    "email",
    "email address",
    "e mail",
    "e mail address",
    "email id",
    "contact email",
    "work email",
    "primary email",
];

interface SpreadsheetData {
    fileName: string;
    headers: string[];
    rows: unknown[][];
    autoNameIndex: number | null;
    autoEmailIndex: number | null;
}

interface ImportedParticipant {
    displayName: string;
    email: string;
    rowNumber: number;
}

type PreviewStatus = "ready" | "duplicate" | "invalid";

interface ImportPreviewRow {
    displayName: string;
    email: string;
    rowNumber: number;
    status: PreviewStatus;
    detail: string;
}

function parseCsvRows(content: string): unknown[][] {
    const rows: string[][] = [];
    let row: string[] = [];
    let cell = "";
    let insideQuotes = false;

    for (let index = 0; index < content.length; index += 1) {
        const character = content[index];
        const nextCharacter = content[index + 1];

        if (insideQuotes) {
            if (character === '"' && nextCharacter === '"') {
                cell += '"';
                index += 1;
            } else if (character === '"') {
                insideQuotes = false;
            } else {
                cell += character;
            }
            continue;
        }

        if (character === '"' && cell.length === 0) {
            insideQuotes = true;
        } else if (character === ",") {
            row.push(cell);
            cell = "";
        } else if (character === "\n" || character === "\r") {
            if (character === "\r" && nextCharacter === "\n") {
                index += 1;
            }
            row.push(cell);
            rows.push(row);
            row = [];
            cell = "";
        } else {
            cell += character;
        }
    }

    if (insideQuotes) {
        throw new Error("The CSV file contains an unclosed quoted field.");
    }

    if (cell.length > 0 || row.length > 0) {
        row.push(cell);
        rows.push(row);
    }

    return rows;
}

async function parseParticipantFile(file: File): Promise<SpreadsheetData> {
    const extension = file.name.split(".").pop()?.toLowerCase();
    let rows: unknown[][];

    if (extension === "csv") {
        rows = parseCsvRows(await file.text());
    } else if (extension === "xlsx") {
        // read-excel-file is a read-only XLSX parser for browser uploads.
        rows = await readSheet(file);
    } else {
        throw new Error("Please select a .csv or .xlsx file.");
    }

    if (rows.length < 2 || !rows[0]?.length) {
        throw new Error("The file must contain a header row and at least one participant.");
    }

    const rawHeaders = rows[0];
    const columnCount = rows.slice(1).reduce(
        (maximum, row) => Math.max(maximum, row.length),
        rawHeaders.length,
    );
    const headers = Array.from({ length: columnCount }, (_, index) => {
        const header = String(rawHeaders[index] ?? "").trim();
        return header || `Column ${index + 1}`;
    });
    const normalizedHeaders = headers.map(normalizeHeader);

    const autoNameIndex = normalizedHeaders.findIndex((header) =>
        NAME_HEADER_ALIASES.includes(header),
    );
    const autoEmailIndex = normalizedHeaders.findIndex((header) =>
        EMAIL_HEADER_ALIASES.includes(header),
    );

    return {
        fileName: file.name,
        headers,
        rows: rows.slice(1),
        autoNameIndex: autoNameIndex >= 0 ? autoNameIndex : null,
        autoEmailIndex: autoEmailIndex >= 0 ? autoEmailIndex : null,
    };
}

function getPreviewRows(
    spreadsheet: SpreadsheetData | null,
    nameColumn: number | null,
    emailColumn: number | null,
    existingParticipants: ParticipantDirectoryItem[],
): ImportPreviewRow[] {
    if (
        !spreadsheet ||
        nameColumn === null ||
        emailColumn === null ||
        nameColumn === emailColumn
    ) {
        return [];
    }

    const existingEmails = new Set(
        existingParticipants.map((participant) => participant.email.trim().toLowerCase()),
    );
    const seenEmails = new Set<string>();
    const preview: ImportPreviewRow[] = [];

    spreadsheet.rows.forEach((row, index) => {
        const displayName = String(row[nameColumn] ?? "").trim();
        const email = String(row[emailColumn] ?? "").trim().toLowerCase();
        const rowNumber = index + 2;

        // Ignore entirely blank rows rather than showing them as invalid.
        if (!displayName && !email) return;

        const validEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

        if (!displayName || displayName.length > 150 || !validEmail) {
            let detail = "Check the selected name and email values.";
            if (!displayName) detail = "Name is missing.";
            else if (displayName.length > 150) detail = "Name is longer than 150 characters.";
            else if (!validEmail) detail = "Email address is invalid.";

            preview.push({ displayName, email, rowNumber, status: "invalid", detail });
            return;
        }

        if (existingEmails.has(email) || seenEmails.has(email)) {
            preview.push({
                displayName,
                email,
                rowNumber,
                status: "duplicate",
                detail: "This email address already exists in the directory or file.",
            });
            return;
        }

        seenEmails.add(email);
        preview.push({ displayName, email, rowNumber, status: "ready", detail: "Ready to import." });
    });

    return preview;
}

export default function ParticipantsPage() {
    const [participants, setParticipants] = useState<ParticipantDirectoryItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [readingFile, setReadingFile] = useState(false);
    const [importing, setImporting] = useState(false);
    const [importProgress, setImportProgress] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [success, setSuccess] = useState<string | null>(null);
    const [search, setSearch] = useState("");
    const [showForm, setShowForm] = useState(false);
    const [displayName, setDisplayName] = useState("");
    const [email, setEmail] = useState("");
    const [groups, setGroups] = useState<ParticipantGroup[]>([]);
    const [newGroupName, setNewGroupName] = useState("");
    const [savingGroup, setSavingGroup] = useState(false);
    const [editingGroupId, setEditingGroupId] = useState<string | null>(null);
    const [groupMemberIds, setGroupMemberIds] = useState<string[]>([]);
    const [spreadsheet, setSpreadsheet] = useState<SpreadsheetData | null>(null);
    const [nameColumn, setNameColumn] = useState<number | null>(null);
    const [emailColumn, setEmailColumn] = useState<number | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const loadParticipants = useCallback(async () => {
        setLoading(true);
        try {
            const response = await listParticipants();
            setParticipants(response.items);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load participants.");
        } finally {
            setLoading(false);
        }
    }, []);

    const loadGroups = useCallback(async () => {
        try {
            setGroups(await listParticipantGroups());
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load participant groups.");
        }
    }, []);

    useEffect(() => {
        let active = true;

        listParticipants()
            .then((response) => {
                if (!active) return;
                setParticipants(response.items);
                setError(null);
            })
            .catch((err: unknown) => {
                if (!active) return;
                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load participants.",
                );
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        listParticipantGroups()
            .then((response) => {
                if (active) setGroups(response);
            })
            .catch((err: unknown) => {
                if (active) {
                    setError(
                        err instanceof Error
                            ? err.message
                            : "Unable to load participant groups.",
                    );
                }
            });

        return () => {
            active = false;
        };
    }, []);

    const filteredParticipants = useMemo(() => {
        const term = search.trim().toLowerCase();
        if (!term) return participants;
        return participants.filter((participant) =>
            `${participant.display_name} ${participant.email}`.toLowerCase().includes(term),
        );
    }, [participants, search]);

    const importPreview = useMemo(
        () => getPreviewRows(spreadsheet, nameColumn, emailColumn, participants),
        [spreadsheet, nameColumn, emailColumn, participants],
    );

    const readyCount = importPreview.filter((row) => row.status === "ready").length;
    const duplicateCount = importPreview.filter((row) => row.status === "duplicate").length;
    const invalidCount = importPreview.filter((row) => row.status === "invalid").length;
    const invalidMapping =
        nameColumn === null ||
        emailColumn === null ||
        nameColumn === emailColumn;

    async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setSuccess(null);
        try {
            await createParticipant({
                display_name: displayName.trim(),
                email: email.trim(),
                source: "user_provided",
            });
            setDisplayName("");
            setEmail("");
            setShowForm(false);
            setSuccess("Participant added to your directory.");
            await loadParticipants();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to add participant.");
        } finally {
            setSaving(false);
        }
    }

    async function handleSelectFile(file: File) {
        setError(null);
        setSuccess(null);
        setImportProgress("");
        setSpreadsheet(null);
        setNameColumn(null);
        setEmailColumn(null);

        const extension = file.name.split(".").pop()?.toLowerCase();
        if (extension !== "csv" && extension !== "xlsx") {
            setError("Please select a .csv or .xlsx file.");
            if (fileInputRef.current) fileInputRef.current.value = "";
            return;
        }

        setReadingFile(true);
        try {
            const parsed = await parseParticipantFile(file);
            setSpreadsheet(parsed);
            setNameColumn(parsed.autoNameIndex);
            setEmailColumn(parsed.autoEmailIndex);

            if (parsed.autoNameIndex === null || parsed.autoEmailIndex === null) {
                setSuccess(
                    "File loaded. ReCallo could not identify both columns automatically; select the Name and Email columns below.",
                );
            } else {
                setSuccess("File loaded. Review the detected columns and participant preview before importing.");
            }
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to read the selected file.");
        } finally {
            setReadingFile(false);
            if (fileInputRef.current) fileInputRef.current.value = "";
        }
    }

    async function handleConfirmImport() {
        if (invalidMapping || readyCount === 0) return;

        const rowsToImport: ImportedParticipant[] = importPreview
            .filter((row) => row.status === "ready")
            .map((row) => ({
                displayName: row.displayName,
                email: row.email,
                rowNumber: row.rowNumber,
            }));

        setImporting(true);
        setError(null);
        setSuccess(null);
        setImportProgress("");

        const failedRows: number[] = [];
        let createdCount = 0;
        const skippedCount = duplicateCount + invalidCount;
        const seenEmails = new Set(
            participants.map((participant) => participant.email.trim().toLowerCase()),
        );

        try {
            for (let index = 0; index < rowsToImport.length; index += 1) {
                const participant = rowsToImport[index];
                const normalizedEmail = participant.email.trim().toLowerCase();

                // Protect against a duplicate added after the preview was generated.
                if (seenEmails.has(normalizedEmail)) continue;

                try {
                    await createParticipant({
                        display_name: participant.displayName,
                        email: normalizedEmail,
                        source: "user_provided",
                    });
                    seenEmails.add(normalizedEmail);
                    createdCount += 1;
                } catch {
                    failedRows.push(participant.rowNumber);
                }

                setImportProgress(
                    `Importing ${index + 1} of ${rowsToImport.length} participants...`,
                );
            }

            await loadParticipants();
            setSuccess(
                `Import finished: ${createdCount} saved, ${skippedCount} skipped (invalid or duplicate), ${failedRows.length} failed.`,
            );

            if (failedRows.length > 0) {
                setError(
                    `Could not import spreadsheet row${failedRows.length === 1 ? "" : "s"} ${failedRows.slice(0, 8).join(", ")}${failedRows.length > 8 ? ", and others" : ""}. Check the names and email addresses, then try again.`,
                );
            }

            setSpreadsheet(null);
            setNameColumn(null);
            setEmailColumn(null);
        } finally {
            setImporting(false);
            setImportProgress("");
        }
    }

    function cancelImport() {
        setSpreadsheet(null);
        setNameColumn(null);
        setEmailColumn(null);
        setError(null);
        setSuccess(null);
        setImportProgress("");
    }

    async function handleCreateGroup(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const name = newGroupName.trim();
        if (!name) return;

        setSavingGroup(true);
        setError(null);
        setSuccess(null);
        try {
            await createParticipantGroup(name);
            setNewGroupName("");
            await loadGroups();
            setSuccess(`Participant group "${name}" created.`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to create participant group.");
        } finally {
            setSavingGroup(false);
        }
    }

    function startManagingGroup(group: ParticipantGroup) {
        setEditingGroupId((current) => current === group.id ? null : group.id);
        setGroupMemberIds(group.participants.map((participant) => participant.id));
    }

    async function handleSaveGroupMembers(group: ParticipantGroup) {
        setSavingGroup(true);
        setError(null);
        setSuccess(null);
        try {
            await updateParticipantGroupMembers(group.id, groupMemberIds);
            await loadGroups();
            setEditingGroupId(null);
            setSuccess(`Members updated for "${group.name}".`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to update group members.");
        } finally {
            setSavingGroup(false);
        }
    }

    async function handleRenameGroup(group: ParticipantGroup) {
        const name = window.prompt("Group name", group.name);
        if (name === null || !name.trim() || name.trim() === group.name) return;
        try {
            await renameParticipantGroup(group.id, name.trim());
            await loadGroups();
            setSuccess("Participant group renamed.");
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to rename participant group.");
        }
    }

    async function handleDeleteGroup(group: ParticipantGroup) {
        if (!window.confirm(`Delete the group "${group.name}"? Participants will remain in your directory.`)) return;
        try {
            await deleteParticipantGroup(group.id);
            setGroups((current) => current.filter((item) => item.id !== group.id));
            if (editingGroupId === group.id) setEditingGroupId(null);
            setSuccess(`Group "${group.name}" deleted. Its participants were not deleted.`);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to delete participant group.");
        }
    }

    async function handleRename(participant: ParticipantDirectoryItem) {
        const updatedName = window.prompt("Participant name", participant.display_name);
        if (updatedName === null || !updatedName.trim() || updatedName.trim() === participant.display_name) {
            return;
        }
        try {
            const updated = await updateParticipant(participant.id, updatedName.trim());
            setParticipants((current) => current.map((item) => item.id === updated.id
                ? { ...item, display_name: updated.display_name }
                : item));
            setSuccess("Participant name updated.");
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to update participant.");
        }
    }

    async function handleDelete(participant: ParticipantDirectoryItem) {
        const confirmed = window.confirm(
            `Remove ${participant.display_name} from your participant directory? Existing meeting records will be kept.`,
        );
        if (!confirmed) return;
        try {
            await deleteParticipant(participant.id);
            setParticipants((current) => current.filter((item) => item.id !== participant.id));
            await loadGroups();
            setSuccess("Participant removed from your directory.");
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to remove participant.");
        }
    }

    function handleExportCsv() {
        const rows = [
            ["Name", "Email"],
            ...participants.map((participant) => [
                participant.display_name,
                participant.email,
            ]),
        ];
        const csv = "\uFEFF" + rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
        const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `recallo-participants-${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    }

    return (
        <div className="space-y-7">
            <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
                <div>
                    <p className="text-sm font-semibold text-indigo-600">WORKSPACE</p>
                    <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">Participants</h1>
                    <p className="mt-2 text-sm text-slate-500">Manage the people you meet with and reuse their details when scheduling.</p>
                </div>
                <div className="flex flex-wrap gap-2">
                    <input
                        ref={fileInputRef}
                        type="file"
                        accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        className="hidden"
                        onChange={(event) => {
                            const file = event.target.files?.[0];
                            if (file) void handleSelectFile(file);
                        }}
                    />
                    <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        disabled={readingFile || importing}
                        className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                        {readingFile || importing ? <RefreshCw size={17} className="animate-spin" /> : <Upload size={17} />}
                        {readingFile ? "Reading file..." : importing ? "Importing..." : "Import CSV / XLSX"}
                    </button>
                    <button
                        type="button"
                        onClick={() => setShowForm((value) => !value)}
                        className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
                    >
                        {showForm ? <X size={17} /> : <Plus size={17} />}
                        {showForm ? "Close" : "Add participant"}
                    </button>
                </div>
            </section>

            <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-800">
                Upload a CSV or Excel file with columns for <strong>Name</strong> and <strong>Email</strong>. ReCallo detects common header names and ignores other columns. Existing participants and duplicate email addresses are skipped.
            </div>

            {importProgress && <p role="status" className="text-sm text-slate-500">{importProgress}</p>}
            {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
            {success && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{success}</div>}

            {spreadsheet && (
                <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
                        <div>
                            <h2 className="text-lg font-bold text-slate-900">Review participant import</h2>
                            <p className="mt-1 text-sm text-slate-500">File: {spreadsheet.fileName}</p>
                            <p className="mt-1 text-sm text-slate-500">Choose which columns contain participant names and email addresses.</p>
                        </div>
                        <button
                            type="button"
                            onClick={cancelImport}
                            disabled={importing}
                            className="inline-flex items-center gap-1 self-start rounded-lg px-3 py-2 text-sm font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50"
                        >
                            <X size={16} /> Cancel
                        </button>
                    </div>

                    <div className="grid gap-4 sm:grid-cols-2">
                        <label className="block">
                            <span className="text-sm font-medium text-slate-700">Name column</span>
                            <select
                                value={nameColumn === null ? "" : String(nameColumn)}
                                onChange={(event) => setNameColumn(event.target.value === "" ? null : Number(event.target.value))}
                                disabled={importing}
                                className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-50"
                            >
                                <option value="">Select the name column</option>
                                {spreadsheet.headers.map((header, index) => (
                                    <option key={`name-${index}`} value={index}>{header}</option>
                                ))}
                            </select>
                        </label>
                        <label className="block">
                            <span className="text-sm font-medium text-slate-700">Email column</span>
                            <select
                                value={emailColumn === null ? "" : String(emailColumn)}
                                onChange={(event) => setEmailColumn(event.target.value === "" ? null : Number(event.target.value))}
                                disabled={importing}
                                className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-50"
                            >
                                <option value="">Select the email column</option>
                                {spreadsheet.headers.map((header, index) => (
                                    <option key={`email-${index}`} value={index}>{header}</option>
                                ))}
                            </select>
                        </label>
                    </div>

                    {invalidMapping ? (
                        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                            Select two different columns for Name and Email to preview the participants.
                        </p>
                    ) : (
                        <>
                            <div className="flex flex-wrap gap-2 text-xs font-medium">
                                <span className="rounded-full bg-emerald-50 px-3 py-1.5 text-emerald-700">{readyCount} ready</span>
                                <span className="rounded-full bg-amber-50 px-3 py-1.5 text-amber-700">{duplicateCount} duplicate</span>
                                <span className="rounded-full bg-red-50 px-3 py-1.5 text-red-700">{invalidCount} invalid</span>
                            </div>

                            <div className="overflow-x-auto rounded-xl border border-slate-200">
                                <table className="w-full min-w-[520px] text-left text-sm">
                                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                                        <tr>
                                            <th className="px-4 py-3 font-semibold">Row</th>
                                            <th className="px-4 py-3 font-semibold">Name</th>
                                            <th className="px-4 py-3 font-semibold">Email</th>
                                            <th className="px-4 py-3 font-semibold">Status</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-slate-100">
                                        {importPreview.slice(0, 8).map((row) => (
                                            <tr key={row.rowNumber}>
                                                <td className="px-4 py-3 text-slate-500">{row.rowNumber}</td>
                                                <td className="px-4 py-3 font-medium text-slate-800">{row.displayName || "—"}</td>
                                                <td className="px-4 py-3 text-slate-600">{row.email || "—"}</td>
                                                <td className="px-4 py-3">
                                                    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${
                                                        row.status === "ready"
                                                            ? "bg-emerald-50 text-emerald-700"
                                                            : row.status === "duplicate"
                                                                ? "bg-amber-50 text-amber-700"
                                                                : "bg-red-50 text-red-700"
                                                    }`}>
                                                        {row.status === "ready" ? "Ready" : row.status === "duplicate" ? "Duplicate" : "Invalid"}
                                                    </span>
                                                </td>
                                            </tr>
                                        ))}
                                        {importPreview.length === 0 && (
                                            <tr>
                                                <td colSpan={4} className="px-4 py-8 text-center text-sm text-slate-500">
                                                    No participant rows were found in the selected columns.
                                                </td>
                                            </tr>
                                        )}
                                    </tbody>
                                </table>
                            </div>
                            {importPreview.length > 8 && (
                                <p className="text-xs text-slate-500">Showing the first 8 of {importPreview.length} non-empty rows.</p>
                            )}
                        </>
                    )}

                    <div className="flex flex-col-reverse justify-end gap-2 sm:flex-row">
                        <button
                            type="button"
                            onClick={cancelImport}
                            disabled={importing}
                            className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                        >
                            Cancel
                        </button>
                        <button
                            type="button"
                            onClick={() => void handleConfirmImport()}
                            disabled={importing || invalidMapping || readyCount === 0}
                            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            {importing && <RefreshCw size={16} className="animate-spin" />}
                            {importing ? "Importing..." : `Import ${readyCount} participants`}
                        </button>
                    </div>
                </section>
            )}

            {showForm && (
                <form onSubmit={(event) => void handleCreate(event)} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-[1fr_1fr_auto] sm:items-end">
                    <label className="block">
                        <span className="text-sm font-medium text-slate-700">Full name</span>
                        <input required maxLength={150} value={displayName} onChange={(event) => setDisplayName(event.target.value)} placeholder="e.g. Sarah Ahmed" className="mt-2 w-full rounded-xl border border-slate-300 px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100" />
                    </label>
                    <label className="block">
                        <span className="text-sm font-medium text-slate-700">Email address</span>
                        <input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="sarah@example.com" className="mt-2 w-full rounded-xl border border-slate-300 px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100" />
                    </label>
                    <button disabled={saving} type="submit" className="rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60">
                        {saving ? "Saving..." : "Save participant"}
                    </button>
                </form>
            )}

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                    <div>
                        <h2 className="text-lg font-bold text-slate-900">Participant groups</h2>
                        <p className="mt-1 text-sm text-slate-500">Organize saved participants into reusable groups for meeting invitations and AI scheduling.</p>
                    </div>
                    <form onSubmit={(event) => void handleCreateGroup(event)} className="flex w-full gap-2 sm:max-w-md">
                        <input
                            value={newGroupName}
                            onChange={(event) => setNewGroupName(event.target.value)}
                            maxLength={100}
                            placeholder="e.g. Interview Applicants"
                            className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                        />
                        <button type="submit" disabled={savingGroup || !newGroupName.trim()} className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50">
                            <FolderPlus size={16} /> Create group
                        </button>
                    </form>
                </div>

                {groups.length === 0 ? (
                    <p className="mt-5 rounded-xl border border-dashed border-slate-200 px-4 py-6 text-center text-sm text-slate-500">No groups yet. Create a group to organize your participants.</p>
                ) : (
                    <div className="mt-5 space-y-3">
                        {groups.map((group) => (
                            <div key={group.id} className="rounded-xl border border-slate-200 p-4">
                                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                                    <div className="min-w-0">
                                        <p className="font-semibold text-slate-900">{group.name}</p>
                                        <p className="mt-1 text-xs text-slate-500">{group.member_count} {group.member_count === 1 ? "member" : "members"}</p>
                                    </div>
                                    <div className="flex items-center gap-2 self-end sm:self-center">
                                        <button type="button" onClick={() => startManagingGroup(group)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                                            {editingGroupId === group.id ? "Close members" : "Manage members"}
                                        </button>
                                        <button type="button" onClick={() => void handleRenameGroup(group)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label={`Rename ${group.name}`}><Pencil size={15} /></button>
                                        <button type="button" onClick={() => void handleDeleteGroup(group)} className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${group.name}`}><Trash2 size={15} /></button>
                                    </div>
                                </div>
                                {editingGroupId === group.id && (
                                    <div className="mt-4 border-t border-slate-100 pt-4">
                                        {participants.length === 0 ? (
                                            <p className="text-sm text-slate-500">Add participants to your directory before assigning group members.</p>
                                        ) : (
                                            <div className="grid max-h-64 gap-2 overflow-y-auto sm:grid-cols-2">
                                                {participants.map((participant) => (
                                                    <label key={participant.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-slate-50">
                                                        <input
                                                            type="checkbox"
                                                            checked={groupMemberIds.includes(participant.id)}
                                                            onChange={(event) => setGroupMemberIds((current) => event.target.checked
                                                                ? [...current, participant.id]
                                                                : current.filter((id) => id !== participant.id))}
                                                            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                                                        />
                                                        <span className="min-w-0">
                                                            <span className="block truncate font-medium text-slate-800">{participant.display_name}</span>
                                                            <span className="block truncate text-xs text-slate-500">{participant.email}</span>
                                                        </span>
                                                    </label>
                                                ))}
                                            </div>
                                        )}
                                        <div className="mt-3 flex justify-end">
                                            <button type="button" onClick={() => void handleSaveGroupMembers(group)} disabled={savingGroup} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50">
                                                {savingGroup ? "Saving..." : "Save members"}
                                            </button>
                                        </div>
                                    </div>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-col gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                        <h2 className="text-lg font-bold text-slate-900">Your directory</h2>
                        <p className="mt-1 text-sm text-slate-500">{participants.length} saved {participants.length === 1 ? "participant" : "participants"}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        <div className="relative min-w-0 flex-1 sm:w-72">
                            <Search size={17} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name or email" className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-indigo-500" />
                        </div>
                        <button
                            type="button"
                            onClick={handleExportCsv}
                            disabled={participants.length === 0}
                            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            <Download size={16} />
                            Export CSV
                        </button>
                        <button type="button" onClick={() => void loadParticipants()} disabled={loading} aria-label="Refresh participants" className="rounded-xl border border-slate-200 p-2.5 text-slate-600 hover:bg-slate-50 disabled:opacity-50">
                            <RefreshCw size={17} className={loading ? "animate-spin" : ""} />
                        </button>
                    </div>
                </div>

                {loading ? (
                    <div className="p-10 text-center text-sm text-slate-500">Loading participants...</div>
                ) : filteredParticipants.length === 0 ? (
                    <div className="flex flex-col items-center px-6 py-14 text-center">
                        <div className="rounded-2xl bg-indigo-50 p-4 text-indigo-600"><Users size={28} /></div>
                        <h3 className="mt-4 font-semibold text-slate-900">{search ? "No matching participants" : "Your directory is empty"}</h3>
                        <p className="mt-1 max-w-md text-sm text-slate-500">{search ? "Try another name or email address." : "Add people manually or save them when ReCallo identifies them during scheduling."}</p>
                    </div>
                ) : (
                    <div className="divide-y divide-slate-100">
                        {filteredParticipants.map((participant) => (
                            <div key={participant.id} className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center">
                                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-sm font-bold text-indigo-700">
                                    {participant.display_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}
                                </div>
                                <div className="min-w-0 flex-1">
                                    <p className="font-semibold text-slate-900">{participant.display_name}</p>
                                    <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500"><Mail size={14} />{participant.email}</p>
                                    <p className="mt-1 text-xs text-slate-400">{participant.meeting_count} {participant.meeting_count === 1 ? "meeting" : "meetings"} · Added {formatDate(participant.created_at)}</p>
                                </div>
                                <div className="flex items-center gap-2 self-end sm:self-center">
                                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">{participant.source === "calendar_history" ? "Calendar history" : "Added manually"}</span>
                                    <button type="button" onClick={() => void handleRename(participant)} aria-label={`Rename ${participant.display_name}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900"><Pencil size={16} /></button>
                                    <button type="button" onClick={() => void handleDelete(participant)} aria-label={`Remove ${participant.display_name}`} className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600"><Trash2 size={16} /></button>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </section>
        </div>
    );
}
