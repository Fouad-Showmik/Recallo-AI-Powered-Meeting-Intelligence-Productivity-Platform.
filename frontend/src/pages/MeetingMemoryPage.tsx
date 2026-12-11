import { useEffect, useState } from "react";
import { BrainCircuit, CalendarDays, Search, Sparkles } from "lucide-react";

import { searchMeetingMemory } from "../api/meetingMemory";
import type { MeetingMemoryResult } from "../api/meetingMemory";
import { getPromptSuggestions } from "../api/prompts";
import type { PromptSuggestion } from "../api/prompts";

function formatDate(value: string | null): string {
    if (!value) return "Meeting date unavailable";
    return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
    }).format(new Date(value));
}

export default function MeetingMemoryPage() {
    const [query, setQuery] = useState("");
    const [results, setResults] = useState<MeetingMemoryResult[]>([]);
    const [searchedQuery, setSearchedQuery] = useState("");
    const [loading, setLoading] = useState(false);
    const [hasSearched, setHasSearched] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [suggestions, setSuggestions] = useState<PromptSuggestion[]>([]);

    useEffect(() => {
        let active = true;

        getPromptSuggestions("meeting_memory")
            .then((response) => {
                if (active) setSuggestions(response.items);
            })
            .catch(() => {
                // Search remains available if MCP prompt suggestions are unavailable.
                if (active) setSuggestions([]);
            });

        return () => {
            active = false;
        };
    }, []);

    async function handleSearch(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!query.trim()) return;
        setLoading(true);
        setError(null);
        setHasSearched(true);
        setSearchedQuery(query.trim());
        try {
            const response = await searchMeetingMemory(query.trim(), 5);
            setResults(response.results);
        } catch (err) {
            setResults([]);
            setError(err instanceof Error ? err.message : "Meeting memory search failed.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="mx-auto max-w-4xl space-y-7">
            <section className="text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><BrainCircuit size={28} /></div>
                <p className="mt-5 text-xs font-bold uppercase tracking-widest text-indigo-600">RECALLO WORKSPACE</p>
                <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">Meeting Memory</h1>
                <p className="mx-auto mt-3 max-w-2xl text-sm leading-6 text-slate-500">Search across your previous meeting discussions and find the context behind decisions, plans and follow-ups.</p>
            </section>

            <form onSubmit={(event) => void handleSearch(event)} className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:flex sm:items-center sm:gap-3 sm:p-4">
                <div className="flex min-w-0 flex-1 items-center gap-3 px-2"><Search size={20} className="shrink-0 text-slate-400" /><input autoFocus value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. What did we decide about the transcript pipeline?" className="w-full border-0 bg-transparent py-3 text-sm outline-none placeholder:text-slate-400" /></div>
                <button type="submit" disabled={loading || !query.trim()} className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50 sm:mt-0 sm:w-auto"><Sparkles size={16} />{loading ? "Searching..." : "Search memory"}</button>
            </form>

            {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

            {loading && <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">Searching your processed meeting transcripts...</div>}

            {!loading && hasSearched && results.length === 0 && !error && (
                <div className="rounded-2xl border border-slate-200 bg-white px-6 py-12 text-center"><div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-500"><Search size={23} /></div><h2 className="mt-4 font-semibold text-slate-900">No matching discussions found</h2><p className="mt-2 text-sm text-slate-500">Try a broader phrase, or check that the relevant meeting transcript has finished processing.</p></div>
            )}

            {!loading && results.length > 0 && (
                <section className="space-y-4">
                    <div className="flex items-center justify-between gap-3"><div><h2 className="font-bold text-slate-900">Relevant discussions</h2><p className="mt-1 text-sm text-slate-500">Results for “{searchedQuery}”</p></div><span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">{results.length} matches</span></div>
                    {results.map((result) => (
                        <article key={result.chunk_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start"><div className="min-w-0"><h3 className="font-semibold text-slate-900">{result.meeting_title}</h3><p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500"><CalendarDays size={13} />{formatDate(result.meeting_start_at)}</p></div><span className="w-fit rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">Similarity {result.cosine_similarity.toFixed(2)}</span></div>
                            <p className="mt-4 whitespace-pre-wrap text-sm leading-7 text-slate-700">{result.content}</p>
                        </article>
                    ))}
                </section>
            )}

            {!hasSearched && suggestions.length > 0 && (
                <div className="grid gap-3 sm:grid-cols-3">
                    {suggestions.map((suggestion) => (
                        <button
                            key={suggestion.name}
                            type="button"
                            onClick={() => setQuery(suggestion.text)}
                            title={suggestion.description || undefined}
                            className="rounded-xl border border-slate-200 bg-white p-4 text-left text-sm text-slate-600 transition hover:border-indigo-200 hover:bg-indigo-50/40"
                        >
                            {suggestion.title}
                        </button>
                    ))}
                </div>
            )}
        </div>
    );
}
