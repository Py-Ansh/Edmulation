import Link from "next/link";
import { FiArrowUpRight } from "react-icons/fi";

export const metadata = {
    title: "About | Edmulation",
    description: "Learn about Edmulation and its approach to interactive learning.",
};

export default function AboutPage() {
    return (
        <main className="min-h-screen bg-[#050507] text-zinc-100">
            <section className="relative overflow-hidden border-b border-white/[0.08] px-6 pb-20 pt-36 sm:pb-28 lg:px-12">
                <div className="pointer-events-none absolute -right-40 top-12 h-96 w-96 rounded-full bg-violet-700/15 blur-[120px]" />
                <div className="relative mx-auto max-w-6xl">
                    <span className="text-xs font-medium uppercase tracking-[0.22em] text-violet-300">
                        About Edmulation
                    </span>
                    <h1 className="mt-6 max-w-4xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">
                        Some ideas make more sense when you can move them around.
                    </h1>
                    <p className="mt-7 max-w-2xl text-base leading-8 text-zinc-400 sm:text-lg">
                        Edmulation is a place to explore scientific and mathematical ideas through interactive simulations. Change a value, watch the system respond, and connect what you see to the ideas behind it.
                    </p>
                    <Link
                        href="/simulations"
                        className="mt-9 inline-flex items-center gap-2 rounded-md bg-violet-600 px-5 py-3 text-sm font-medium text-white transition hover:bg-violet-500"
                    >
                        Browse simulations
                        <FiArrowUpRight size={16} />
                    </Link>
                </div>
            </section>

            <section className="px-6 py-20 sm:py-24 lg:px-12">
                <div className="mx-auto grid max-w-6xl gap-12 md:grid-cols-[0.8fr_1.2fr] md:gap-20">
                    <div>
                        <span className="text-xs font-medium uppercase tracking-[0.2em] text-violet-300">
                            How it works
                        </span>
                        <h2 className="mt-5 text-3xl font-semibold tracking-tight sm:text-4xl">
                            Learn through a better kind of feedback.
                        </h2>
                    </div>
                    <div className="space-y-7 text-sm leading-7 text-zinc-400 sm:text-base">
                        <p>
                            A formula describes a relationship. A simulation lets you test that relationship. Adjust mass, speed, concentration, or another input and see what changes in the model and its graphs.
                        </p>
                        <p>
                            The goal is to give you room to ask your own questions. Try a value, compare the result, and use the explanation or AI Tutor when you want another way into the topic.
                        </p>
                    </div>
                </div>
            </section>

            <section className="border-y border-white/[0.08] bg-white/[0.02] px-6 py-16 lg:px-12">
                <div className="mx-auto grid max-w-6xl gap-10 sm:grid-cols-3 sm:gap-8">
                    <div>
                        <h3 className="text-base font-semibold text-white">Explore a model</h3>
                        <p className="mt-3 text-sm leading-6 text-zinc-400">
                            Open a simulation and get familiar with the system before changing anything.
                        </p>
                    </div>
                    <div>
                        <h3 className="text-base font-semibold text-white">Change one thing</h3>
                        <p className="mt-3 text-sm leading-6 text-zinc-400">
                            Move a control and follow the effect through the animation, values, and graphs.
                        </p>
                    </div>
                    <div>
                        <h3 className="text-base font-semibold text-white">Ask why</h3>
                        <p className="mt-3 text-sm leading-6 text-zinc-400">
                            Use the equations and explanations to connect the visible result to the underlying idea.
                        </p>
                    </div>
                </div>
            </section>

            <section className="px-6 py-20 text-center sm:py-24 lg:px-12">
                <p className="text-sm text-zinc-400">Start with a question you have always wanted to test.</p>
                <Link
                    href="/explore"
                    className="mt-5 inline-flex items-center gap-2 text-sm font-medium text-violet-300 transition hover:text-violet-200"
                >
                    Go to Discover
                    <FiArrowUpRight size={15} />
                </Link>
            </section>
        </main>
    );
}
