"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { FaArrowLeft, FaSave } from "react-icons/fa";

import { useAuth } from "@/context/AuthContext";
import simulationAPI from "@/lib/simulation";

export default function EditSimulationClient({ slug }) {
    const router = useRouter();

    const { accessToken, loading: authLoading } = useAuth();

    const [simulation, setSimulation] = useState(null);

    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [category, setCategory] = useState("other");
    const [tags, setTags] = useState("");

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        if (authLoading) return;

        if (!accessToken) {
            return;
        }

        let active = true;

        async function fetchSimulation() {
            try {
                setLoading(true);
                setError("");

                const data = await simulationAPI.getBySlug(
                    slug,
                    accessToken
                );

                if (!active) return;

                const item = data.simulation;

                setSimulation(item);
                setName(item.name || "");
                setDescription(item.description || "");
                setCategory(item.category || "other");
                setTags((item.tags || []).join(", "));
            } catch (err) {
                if (active) {
                    setError(
                        err.response?.data?.message ||
                        "Failed to load simulation"
                    );
                }
            } finally {
                if (active) {
                    setLoading(false);
                }
            }
        }

        fetchSimulation();

        return () => {
            active = false;
        };
    }, [slug, accessToken, authLoading]);

    async function handleSubmit(event) {
        event.preventDefault();

        if (!simulation) return;

        try {
            setSaving(true);
            setError("");

            const updatedData = {
                name: name.trim(),
                description: description.trim(),
                category,
                tags: tags
                    .split(",")
                    .map((tag) => tag.trim())
                    .filter(Boolean),
            };

            await simulationAPI.update(
                simulation._id,
                updatedData,
                accessToken
            );

            router.push(`/simulation/${simulation.slug}`);
            router.refresh();
        } catch (err) {
            setError(
                err.response?.data?.message ||
                "Failed to update simulation"
            );
        } finally {
            setSaving(false);
        }
    }

    if (authLoading || (loading && accessToken)) {
        return (
            <main className="min-h-screen pt-24 px-4 lg:px-12 text-white">
                <div className="max-w-5xl mx-auto">
                    <div className="h-8 w-48 rounded bg-zinc-800 animate-pulse" />
                    <div className="mt-6 h-64 rounded-xl bg-zinc-800/50 animate-pulse" />
                </div>
            </main>
        );
    }

    if (!accessToken && !simulation) {
        return (
            <main className="min-h-screen pt-24 px-4 lg:px-12 text-white">
                <div className="max-w-5xl mx-auto">
                    <p className="text-red-400">Please log in to edit this simulation.</p>
                    <Link
                        href="/login"
                        className="inline-flex items-center gap-2 mt-5 text-sm text-zinc-400 hover:text-white transition"
                    >
                        <FaArrowLeft size={12} />
                        Log in
                    </Link>
                </div>
            </main>
        );
    }

    if (error && !simulation) {
        return (
            <main className="min-h-screen pt-24 px-4 lg:px-12 text-white">
                <div className="max-w-5xl mx-auto">
                    <p className="text-red-400">{error}</p>

                    <Link
                        href="/dashboard"
                        className="inline-flex items-center gap-2 mt-5 text-sm text-zinc-400 hover:text-white transition"
                    >
                        <FaArrowLeft size={12} />
                        Back to dashboard
                    </Link>
                </div>
            </main>
        );
    }

    return (
        <main className="min-h-screen pt-24 pb-12 px-4 lg:px-12 text-white">
            <div className="max-w-5xl mx-auto">

                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
                    <div>
                        <Link
                            href={`/simulation/${simulation.slug}`}
                            className="inline-flex items-center gap-2 text-sm !text-zinc-500 hover:text-white transition"
                        >
                            <FaArrowLeft size={12} />
                            Back to simulation
                        </Link>

                        <h1 className="text-3xl font-semibold mt-5">
                            Edit simulation
                        </h1>

                        <p className="mt-2 text-sm text-zinc-500">
                            Update your simulation details and content
                        </p>
                    </div>
                </div>

                <form onSubmit={handleSubmit} className="space-y-6">

                    <section className="rounded-xl border border-white/10 bg-white/[0.02] p-5 sm:p-6">
                        <h2 className="text-lg font-medium">
                            Basic information
                        </h2>

                        <p className="text-sm text-zinc-500 mt-1 mb-6">
                            Information displayed on your simulation page
                        </p>

                        <div className="space-y-5">
                            <div>
                                <label className="block text-sm text-zinc-300 mb-2">
                                    Simulation name
                                </label>

                                <input
                                    type="text"
                                    required
                                    maxLength={100}
                                    value={name}
                                    onChange={(e) => setName(e.target.value)}
                                    placeholder="Enter simulation name"
                                    className="w-full rounded-lg border border-white/10 bg-white/[0.03] px-4 py-3 text-sm outline-none focus:border-indigo-500 transition"
                                />
                            </div>

                            <div>
                                <label className="block text-sm text-zinc-300 mb-2">
                                    Description
                                </label>

                                <textarea
                                    required
                                    rows={4}
                                    maxLength={1000}
                                    value={description}
                                    onChange={(e) => setDescription(e.target.value)}
                                    placeholder="Describe your simulation"
                                    className="w-full resize-y rounded-lg border border-white/10 bg-white/[0.03] px-4 py-3 text-sm outline-none focus:border-indigo-500 transition"
                                />
                            </div>

                            <div>
                                <label className="block text-sm text-zinc-300 mb-2">
                                    Category
                                </label>

                                <select
                                    value={category}
                                    onChange={(e) => setCategory(e.target.value)}
                                    className="w-full rounded-lg border border-white/10 bg-[#101014] px-4 py-3 text-sm outline-none focus:border-indigo-500 transition"
                                >
                                    <option value="physics">Physics</option>
                                    <option value="chemistry">Chemistry</option>
                                    <option value="biology">Biology</option>
                                    <option value="mathematics">Mathematics</option>
                                    <option value="other">Other</option>
                                </select>
                            </div>

                            <div>
                                <label className="block text-sm text-zinc-300 mb-2">
                                    Tags
                                </label>

                                <input
                                    type="text"
                                    value={tags}
                                    onChange={(e) => setTags(e.target.value)}
                                    placeholder="physics, motion, mechanics"
                                    className="w-full rounded-lg border border-white/10 bg-white/[0.03] px-4 py-3 text-sm outline-none focus:border-indigo-500 transition"
                                />

                                <p className="mt-2 text-xs text-zinc-500">
                                    Separate multiple tags with commas
                                </p>
                            </div>
                        </div>
                    </section>

                    {error && (
                        <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-400">
                            {error}
                        </div>
                    )}

                    <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-end gap-3 border-t border-white/10 pt-6">
                        <Link
                            href={`/simulation/${simulation.slug}`}
                            className="rounded-lg border border-white/10 px-5 py-3 text-center text-sm text-zinc-300 hover:bg-white/5 transition"
                        >
                            Cancel
                        </Link>

                        <button
                            type="submit"
                            disabled={saving}
                            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-medium text-white hover:bg-indigo-500 transition disabled:opacity-50"
                        >
                            <FaSave size={13} />
                            {saving ? "Saving changes..." : "Save changes"}
                        </button>
                    </div>
                </form>
            </div>
        </main>
    );
}
