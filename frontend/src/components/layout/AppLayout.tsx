import { useState } from "react";

import {
    Activity,
    BarChart3,
    Bot,
    BrainCircuit,
    CalendarDays,
    FileText,
    LayoutDashboard,
    ListChecks,
    LogOut,
    Menu,
    Settings,
    Users,
    X,
} from "lucide-react";

import type { LucideIcon } from "lucide-react";

import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../../hooks/useAuth";

interface NavigationItem {
    label: string;
    path: string;
    icon: LucideIcon;
    end?: boolean;
}

const mainNavigation: NavigationItem[] = [
    {
        label: "Overview",
        path: "/",
        icon: LayoutDashboard,
        end: true,
    },
    {
        label: "Meetings",
        path: "/meetings",
        icon: CalendarDays,
    },
    {
        label: "Participants",
        path: "/participants",
        icon: Users,
    },
];

const intelligenceNavigation: NavigationItem[] = [
    {
        label: "AI Assistant",
        path: "/assistant",
        icon: Bot,
    },

    {
        label: "Transcripts",
        path: "/transcripts",
        icon: FileText,
    },
    {
        label: "Action Items",
        path: "/action-items",
        icon: ListChecks,
    },
    {
        label: "Meeting Memory",
        path: "/meeting-memory",
        icon: BrainCircuit,
    },
    {
        label: "Analytics",
        path: "/analytics",
        icon: BarChart3,
    },
];

export default function AppLayout() {
    const { user, logout } = useAuth();
    const navigate = useNavigate();

    const [mobileOpen, setMobileOpen] = useState(false);

    const initials = (user?.display_name ?? user?.email ?? "R")
        .split(/[\s@]+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((part) => part[0])
        .join("")
        .toUpperCase();

    async function handleLogout() {
        try {
            await logout();
        } catch {
            // The local authenticated state is cleared even if
            // the logout request cannot reach the backend.
        } finally {
            navigate("/login", { replace: true });
        }
    }

    function renderNavigation(items: NavigationItem[]) {
        return items.map((item) => {
            const Icon = item.icon;

            return (
                <NavLink
                    key={item.path}
                    to={item.path}
                    end={item.end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                        [
                            "flex items-center gap-3 rounded-xl px-3.5 py-3 text-sm font-medium transition",
                            isActive
                                ? "bg-indigo-600 text-white shadow-lg shadow-indigo-950/20"
                                : "text-slate-400 hover:bg-white/5 hover:text-white",
                        ].join(" ")
                    }
                >
                    <Icon size={19} />
                    {item.label}
                </NavLink>
            );
        });
    }

    return (
        <div className="min-h-screen bg-slate-50 text-slate-900">
            {mobileOpen && (
                <button
                    type="button"
                    aria-label="Close navigation"
                    onClick={() => setMobileOpen(false)}
                    className="fixed inset-0 z-40 bg-slate-950/50 lg:hidden"
                />
            )}

            <aside
                className={[
                    "fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-slate-950 text-white transition-transform duration-200",
                    mobileOpen ? "translate-x-0" : "-translate-x-full",
                    "lg:translate-x-0",
                ].join(" ")}
            >
                <div className="flex h-20 items-center justify-between border-b border-white/10 px-6">
                    <div className="flex items-center gap-3">
                        <img
                            src="/recallo-icon.png"
                            alt="Recallo"
                            className="h-11 w-11 shrink-0 object-contain"
                        />
                        <span className="text-xl font-bold tracking-tight">
                            Recallo
                        </span>
                    </div>

                    <button
                        type="button"
                        onClick={() => setMobileOpen(false)}
                        className="rounded-lg p-2 text-slate-400 hover:bg-white/10 lg:hidden"
                        aria-label="Close menu"
                    >
                        <X size={20} />
                    </button>
                </div>

                <div className="flex-1 overflow-y-auto px-4 py-7">
                    <p className="mb-3 px-3 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">
                        Workspace
                    </p>

                    <nav className="space-y-1">
                        {renderNavigation(mainNavigation)}
                    </nav>

                    <p className="mb-3 mt-9 px-3 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">
                        Intelligence
                    </p>

                    <nav className="space-y-1">
                        {renderNavigation(intelligenceNavigation)}
                    </nav>
                </div>

                <div className="border-t border-white/10 p-4">
                    <NavLink
                        to="/settings"
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                            [
                                "mb-3 flex items-center gap-3 rounded-xl px-3.5 py-3 text-sm transition",
                                isActive
                                    ? "bg-white/10 text-white"
                                    : "text-slate-400 hover:bg-white/5 hover:text-white",
                            ].join(" ")
                        }
                    >
                        <Settings size={19} />
                        Settings
                    </NavLink>

                    <div className="flex items-center gap-3 rounded-xl bg-white/5 p-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-indigo-500 text-sm font-bold text-white">
                            {initials}
                        </div>

                        <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-semibold text-white">
                                {user?.display_name || "Recallo User"}
                            </p>
                            <p className="truncate text-xs text-slate-400">
                                {user?.email}
                            </p>
                        </div>

                        <button
                            type="button"
                            onClick={() => void handleLogout()}
                            title="Sign out"
                            className="rounded-lg p-2 text-slate-400 transition hover:bg-white/10 hover:text-white"
                        >
                            <LogOut size={17} />
                        </button>
                    </div>

                    <p className="mt-4 border-t border-slate-700/50 px-2 pt-3 text-center text-[10px] tracking-wide text-slate-500">
                        © {new Date().getFullYear()}{" "}
                        <span className="font-medium text-slate-400">
                            Mutasim Fouad Showmik
                        </span>
                    </p>
                </div>
            </aside>

            <div className="min-h-screen lg:pl-72">
                <header className="sticky top-0 z-30 flex h-20 items-center justify-between border-b border-slate-200 bg-white/90 px-5 backdrop-blur-xl sm:px-8">
                    <div className="flex items-center gap-3">
                        <button
                            type="button"
                            onClick={() => setMobileOpen(true)}
                            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
                            aria-label="Open navigation"
                        >
                            <Menu size={22} />
                        </button>

                        <div>
                            <p className="text-sm font-semibold text-slate-900">
                                Meeting intelligence workspace
                            </p>
                            <p className="mt-0.5 text-xs text-slate-500">
                                Your meetings, decisions and productivity
                            </p>
                        </div>
                    </div>

                    <div className="hidden items-center gap-3 sm:flex">
                        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-2">
                            <Activity size={15} className="text-emerald-600" />
                            <span className="text-xs font-medium text-slate-600">
                                Workspace active
                            </span>
                        </div>
                    </div>
                </header>

                <main className="mx-auto max-w-[1600px] p-5 sm:p-8">
                    <Outlet />
                </main>
            </div>
        </div>
    );
}