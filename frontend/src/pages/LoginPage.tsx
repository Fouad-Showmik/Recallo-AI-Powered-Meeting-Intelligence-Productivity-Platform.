import {
    ArrowRight,
    CalendarDays,
    ChartNoAxesCombined,
    FileText,
    ListChecks,
    ShieldCheck,
} from "lucide-react";

import { Navigate } from "react-router-dom";

import { API_BASE_URL } from "../api/client";
import { useAuth } from "../hooks/useAuth";

const features = [
    {
        icon: CalendarDays,
        title: "Intelligent scheduling",
        description: "Plan meetings and coordinate availability.",
    },
    {
        icon: FileText,
        title: "Meeting intelligence",
        description: "Turn conversations into summaries and decisions.",
    },
    {
        icon: ListChecks,
        title: "Action tracking",
        description: "Keep tasks, owners and deadlines organized.",
    },
    {
        icon: ChartNoAxesCombined,
        title: "Productivity analytics",
        description: "Understand your meeting and workload patterns.",
    },
];

export default function LoginPage() {
    const { user, loading, error } = useAuth();

    if (loading) {
        return (
            <div className="flex min-h-screen items-center justify-center">
                <div className="h-8 w-8 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
            </div>
        );
    }

    if (user) {
        return <Navigate to="/" replace />;
    }

    return (
        <main className="grid min-h-screen bg-white lg:grid-cols-2">
            <section className="relative hidden overflow-hidden bg-slate-950 px-12 py-14 text-white lg:flex lg:flex-col lg:justify-between xl:px-20">
                <div className="absolute -right-32 -top-32 h-96 w-96 rounded-full bg-indigo-600/20 blur-3xl" />
                <div className="absolute -bottom-40 -left-20 h-96 w-96 rounded-full bg-blue-500/20 blur-3xl" />

                <div className="relative flex items-center gap-3">
                    <img
                        src="/recallo-icon.png"
                        alt=""
                        className="h-8 w-8 shrink-0 object-contain"
                    />
                    <span className="text-2xl font-bold tracking-tight">
                        Recallo
                    </span>
                </div>

                <div className="relative max-w-xl">
                    <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-indigo-200">
                        <ShieldCheck size={16} />
                        Your intelligent meeting workspace
                    </div>

                    <h1 className="text-5xl font-semibold leading-tight tracking-tight xl:text-6xl">
                        Make every meeting
                        <span className="block text-indigo-400">
                            more meaningful.
                        </span>
                    </h1>

                    <p className="mt-6 max-w-lg text-lg leading-8 text-slate-400">
                        Schedule intelligently, capture conversations,
                        preserve decisions and turn meetings into meaningful
                        progress.
                    </p>

                    <div className="mt-12 grid gap-7 sm:grid-cols-2">
                        {features.map((feature) => {
                            const Icon = feature.icon;

                            return (
                                <div key={feature.title} className="flex gap-3">
                                    <div className="h-fit rounded-lg bg-white/10 p-2 text-indigo-300">
                                        <Icon size={19} />
                                    </div>

                                    <div>
                                        <h3 className="text-sm font-semibold">
                                            {feature.title}
                                        </h3>
                                        <p className="mt-1 text-xs leading-5 text-slate-400">
                                            {feature.description}
                                        </p>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>

                <p className="relative text-xs text-slate-500">
                    Recallo · AI-powered meeting intelligence
                </p>
            </section>

            <section className="flex items-center justify-center px-6 py-16">
                <div className="w-full max-w-md">
                    <div className="mb-12 flex items-center gap-3 lg:hidden">
                        <img
                            src="/recallo-icon.png"
                            alt=""
                            className="h-8 w-8 shrink-0 object-contain"
                        />
                        <span className="text-2xl font-bold text-slate-900">
                            Recallo
                        </span>
                    </div>

                    <div className="mb-10">
                        <p className="mb-3 text-sm font-semibold uppercase tracking-widest text-indigo-600">
                            Welcome to Recallo
                        </p>

                        <h2 className="text-3xl font-bold tracking-tight text-slate-900">
                            Sign in to your workspace
                        </h2>

                        <p className="mt-3 leading-7 text-slate-500">
                            Access your meetings, transcripts, action items
                            and productivity insights.
                        </p>
                    </div>
                    {/* Beta Testing Notice */}
                    <div className="mb-6 rounded-xl border border-indigo-100 bg-indigo-50/70 p-4">
                        <div className="flex items-start gap-3">
                            <div className="rounded-lg bg-white p-2 text-indigo-600">
                                <CalendarDays size={19} />
                            </div>

                            <div>
                                <h3 className="text-sm font-semibold text-slate-900">
                                    ReCallo is currently in beta
                                </h3>

                                <p className="mt-1 text-sm leading-6 text-slate-600">
                                    Access is currently limited to approved testers.
                                    ReCallo requests Google Calendar permissions to
                                    check your availability and create meeting events.
                                    Meetings are created only after your explicit approval.
                                </p>

                                <p className="mt-2 text-xs font-medium text-indigo-700">
                                    Thank you for helping us improve ReCallo!
                                </p>
                            </div>
                        </div>
                    </div>

                    {error && (
                        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                            {error}
                        </div>
                    )}

                    <a
                        href={`${API_BASE_URL}/auth/google/login`}
                        className="flex w-full items-center justify-center gap-3 rounded-xl bg-slate-950 px-5 py-4 font-semibold text-white shadow-lg shadow-slate-900/10 transition hover:bg-slate-800"
                    >
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-white text-sm font-bold text-blue-600">
                            G
                        </span>
                        Continue with Google
                        <ArrowRight size={18} />
                    </a>

                    <div className="mt-8 flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
                        <ShieldCheck className="mt-0.5 shrink-0 text-emerald-600" size={19} />

                        <p className="text-xs leading-6 text-slate-500">
                            Your account is authenticated through Google.
                            Recallo uses your authenticated browser session to
                            protect your workspace.
                        </p>
                    </div>
                </div>
            </section>
        </main>
    );
}