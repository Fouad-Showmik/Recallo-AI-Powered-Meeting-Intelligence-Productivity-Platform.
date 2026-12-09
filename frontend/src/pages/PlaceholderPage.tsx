import { ArrowRight, Construction } from "lucide-react";

interface PlaceholderPageProps {
    title: string;
    description: string;
    nextStep: string;
}

export default function PlaceholderPage({
    title,
    description,
    nextStep,
}: PlaceholderPageProps) {
    return (
        <div className="flex min-h-[65vh] items-center justify-center">
            <div className="max-w-lg text-center">
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                    <Construction size={30} />
                </div>

                <p className="mt-7 text-xs font-bold uppercase tracking-widest text-indigo-600">
                    Recallo workspace
                </p>

                <h1 className="mt-3 text-3xl font-bold text-slate-900">
                    {title}
                </h1>

                <p className="mt-4 leading-7 text-slate-500">
                    {description}
                </p>

                <div className="mt-8 rounded-xl border border-slate-200 bg-white p-5 text-left">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-400">
                        Upcoming implementation
                    </p>

                    <div className="mt-3 flex items-center gap-3">
                        <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                            <ArrowRight size={17} />
                        </div>

                        <p className="text-sm font-medium text-slate-700">
                            {nextStep}
                        </p>
                    </div>
                </div>
            </div>
        </div>
    );
}