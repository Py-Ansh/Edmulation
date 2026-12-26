import Link from "next/link";
import { FiActivity, FiAperture, FiArrowUpRight, FiCpu, FiGrid } from "react-icons/fi";

export const metadata = {
    title: "Subjects | Edmulation",
    description: "Explore physics, chemistry, biology, and mathematics with interactive simulations.",
};

const subjects = [
    {
        name: "Physics",
        icon: FiActivity,
        description: "Follow motion, forces, fields, and energy as the conditions change.",
        examples: "Double pendulums · Buoyancy · Electromagnetism",
    },
    {
        name: "Chemistry",
        icon: FiAperture,
        description: "Explore reactions, concentration, and the structures that shape chemical behavior.",
        examples: "Acids and bases · Molecules · Reaction rates",
    },
    {
        name: "Biology",
        icon: FiCpu,
        description: "Look at living systems from cell processes to electrical activity in neurons.",
        examples: "Cell division · Neurons · Ecosystems",
    },
    {
        name: "Mathematics",
        icon: FiGrid,
        description: "See how changing inputs affects a function, shape, or evolving system.",
        examples: "Functions · Geometry · Probability",
    },
];

export default function SubjectsPage() {
    return (
        <main className="min-h-screen bg-[#050507] px-6 pb-24 pt-32 text-zinc-100 lg:px-12">
            <div className="mx-auto max-w-6xl">
                <div className="max-w-3xl">
                    <h1 className="mt-5 text-4xl font-semibold tracking-tight sm:text-6xl">
                        Pick a subject. Follow the question
                    </h1>
                    <p className="mt-6 max-w-2xl text-sm leading-7 text-zinc-400 sm:text-base">
                        Start with a field you are studying, or choose a topic that has been on your mind. The simulation browser brings the available models together in one place.
                    </p>
                </div>

                <div className="mt-14 grid gap-4 sm:grid-cols-2">
                    {subjects.map((subject) => {
                        const Icon = subject.icon;

                        return (
                            <Link
                                key={subject.name}
                                href="/simulations"
                                className="group rounded-xl border border-white/[0.08] bg-[#0c0c10] p-6 transition hover:border-violet-400/40 hover:bg-[#101015] sm:p-8"
                            >
                                <div className="flex items-start justify-between gap-4">
                                    <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-violet-400/20 bg-violet-500/10 text-violet-300">
                                        <Icon size={20} />
                                    </div>
                                    <FiArrowUpRight className="mt-1 text-zinc-600 transition group-hover:text-violet-300" size={18} />
                                </div>
                                <h2 className="mt-8 text-xl font-semibold">{subject.name}</h2>
                                <p className="mt-3 max-w-lg text-sm leading-6 text-zinc-400">
                                    {subject.description}
                                </p>
                                <p className="mt-6 border-t border-white/[0.07] pt-4 text-xs leading-5 text-zinc-500">
                                    {subject.examples}
                                </p>
                            </Link>
                        );
                    })}
                </div>

                <div className="mt-14 flex flex-col items-start justify-between gap-5 rounded-xl border border-white/[0.08] bg-white/[0.025] p-6 sm:flex-row sm:items-center sm:p-8">
                    <div>
                        <h2 className="text-lg font-semibold">Have a topic in mind?</h2>
                        <p className="mt-2 text-sm text-zinc-400">
                            Search the library or use the simulation builder to explore your own idea.
                        </p>
                    </div>
                    <Link
                        href="/explore"
                        className="inline-flex shrink-0 items-center gap-2 rounded-md bg-violet-600 px-5 py-3 text-sm font-medium text-white transition hover:bg-violet-500"
                    >
                        Open Discover
                        <FiArrowUpRight size={16} />
                    </Link>
                </div>
            </div>
        </main>
    );
}
