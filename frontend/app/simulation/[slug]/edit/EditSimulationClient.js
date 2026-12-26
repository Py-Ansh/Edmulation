"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { FaArrowLeft, FaSave } from "react-icons/fa";
import {
    FiArrowUpRight,
    FiCheck,
    FiChevronDown,
    FiClock,
    FiRotateCcw,
    FiZap,
} from "react-icons/fi";

import { useAuth } from "@/context/AuthContext";
import simulationAPI from "@/lib/simulation";
import {
    DEFAULT_MODEL,
    MODEL_OPTIONS,
    RENDER_MODE_OPTIONS,
    getModelLabel,
} from "@/lib/models";

function formatRenderModeBadge(mode) {
    if (mode === "2d") return "2D";
    if (mode === "3d") return "3D";
    return "2D + 3D";
}

function formatTimestamp(iso) {
    if (!iso) return "";
    try {
        return new Date(iso).toLocaleString(undefined, {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        });
    } catch {
        return "";
    }
}

export default function EditSimulationClient({ slug }) {
    const router = useRouter();

    const { user, accessToken, loading: authLoading } = useAuth();

    const [simulation, setSimulation] = useState(null);
    const [versions, setVersions] = useState([]);
    const [currentVersion, setCurrentVersion] = useState(1);

    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [category, setCategory] = useState("other");
    const [tags, setTags] = useState("");

    const [editInstruction, setEditInstruction] = useState("");
    const [selectedModel, setSelectedModel] = useState(DEFAULT_MODEL);
    const [modelMenuOpen, setModelMenuOpen] = useState(false);
    const [targetRenderMode, setTargetRenderMode] = useState("");
    const [aiEditing, setAiEditing] = useState(false);
    const [aiMessage, setAiMessage] = useState("");
    const [aiStatus, setAiStatus] = useState("idle");
    const [restoringVersion, setRestoringVersion] = useState(null);

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    const modelMenuRef = useRef(null);

    useEffect(() => {
        if (!modelMenuOpen) return;
        const handleClickOutside = (event) => {
            if (modelMenuRef.current && !modelMenuRef.current.contains(event.target)) {
                setModelMenuOpen(false);
            }
        };
        const handleEscape = (event) => {
            if (event.key === "Escape") {
                setModelMenuOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        document.addEventListener("keydown", handleEscape);
        return () => {
            document.removeEventListener("mousedown", handleClickOutside);
            document.removeEventListener("keydown", handleEscape);
        };
    }, [modelMenuOpen]);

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
                setCurrentVersion(item.currentVersion || 1);
                setVersions(Array.isArray(item.versions) ? item.versions : []);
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

    const ownerId =
        typeof simulation?.userId === "object"
            ? simulation?.userId?._id
            : simulation?.userId;
    const isOwner = Boolean(
        user?.id && ownerId && String(user.id) === String(ownerId)
    );

    async function handleAiEdit(event) {
        event.preventDefault();
        if (!simulation || aiEditing) return;

        const cleaned = editInstruction.trim();
        if (cleaned.length < 2) {
            setAiStatus("error");
            setAiMessage("Please enter an edit instruction (at least 2 characters).");
            return;
        }

        try {
            setAiEditing(true);
            setAiStatus("loading");
            setAiMessage("Updating your simulation... This can take a few minutes.");
            setError("");

            const payload = {
                instruction: cleaned,
                model: selectedModel,
            };
            if (targetRenderMode) {
                payload.render_mode = targetRenderMode;
            }

            const data = await simulationAPI.aiEdit(
                simulation._id,
                payload,
                accessToken
            );

            const updated = data.simulation;
            setSimulation((prev) => ({
                ...prev,
                ...updated,
                userId: prev?.userId || updated.userId,
            }));
            setCurrentVersion(updated.currentVersion || 1);
            setVersions(Array.isArray(updated.versions) ? updated.versions : []);
            setEditInstruction("");
            setAiStatus("success");
            setAiMessage(
                `Saved as version ${updated.currentVersion}. Your previous versions are preserved below.`
            );
        } catch (err) {
            const selectedModelLabel = getModelLabel(selectedModel);
            setAiStatus("error");
            if (err.response?.status === 503) {
                setAiMessage(
                    `${selectedModelLabel} is unavailable across all API keys right now (503). Please choose another model from the dropdown and try again.`
                );
            } else {
                setAiMessage(
                    err.response?.data?.message ||
                    err.message ||
                    "Failed to edit simulation with AI."
                );
            }
        } finally {
            setAiEditing(false);
        }
    }

    async function handleRestoreVersion(versionNumber) {
        if (!simulation || restoringVersion !== null || versionNumber === currentVersion) {
            return;
        }

        try {
            setRestoringVersion(versionNumber);
            setAiStatus("idle");
            setAiMessage("");
            setError("");

            const data = await simulationAPI.restoreVersion(
                simulation._id,
                versionNumber,
                accessToken
            );

            const updated = data.simulation;
            setSimulation((prev) => ({
                ...prev,
                ...updated,
                userId: prev?.userId || updated.userId,
            }));
            setCurrentVersion(updated.currentVersion || versionNumber);
            setVersions(Array.isArray(updated.versions) ? updated.versions : []);
            setAiStatus("success");
            setAiMessage(`Restored version ${versionNumber} as the active simulation.`);
        } catch (err) {
            setAiStatus("error");
            setAiMessage(
                err.response?.data?.message ||
                `Failed to restore version ${versionNumber}.`
            );
        } finally {
            setRestoringVersion(null);
        }
    }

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

    if (simulation && !isOwner) {
        return (
            <main className="min-h-screen pt-24 px-4 lg:px-12 text-white">
                <div className="max-w-5xl mx-auto">
                    <p className="text-red-400">
                        You do not have permission to edit this simulation.
                    </p>
                    <Link
                        href={`/simulation/${simulation.slug}`}
                        className="inline-flex items-center gap-2 mt-5 text-sm text-zinc-400 hover:text-white transition"
                    >
                        <FaArrowLeft size={12} />
                        Back to simulation
                    </Link>
                </div>
            </main>
        );
    }

    const activeModelObj =
        MODEL_OPTIONS.find((item) => item.value === selectedModel) || MODEL_OPTIONS[4];

    return (
        <main className="min-h-screen pt-24 pb-16 px-4 lg:px-12 text-white">
            <div className="max-w-5xl mx-auto space-y-6">

                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-2">
                    <div>
                        <Link
                            href={`/simulation/${simulation.slug}`}
                            className="inline-flex items-center gap-2 text-sm !text-zinc-500 hover:text-white transition"
                        >
                            <FaArrowLeft size={12} />
                            Back to simulation
                        </Link>

                        <div className="flex flex-wrap items-center gap-3 mt-4">
                            <h1 className="text-3xl font-semibold">
                                Edit simulation
                            </h1>
                            <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-600/20 border border-indigo-500/40 text-indigo-300">
                                Active: v{currentVersion}
                            </span>
                        </div>

                        <p className="mt-2 text-sm text-zinc-500">
                            Modify with AI, restore earlier versions, or update metadata
                        </p>
                    </div>

                    <Link
                        href={`/simulation/${simulation.slug}`}
                        className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.08] px-4 py-2.5 text-sm text-zinc-200 transition self-start sm:self-auto"
                    >
                        Open live simulation
                        <FiArrowUpRight size={15} />
                    </Link>
                </div>

                {/* AI Edit Section */}
                <section className="rounded-xl border border-indigo-500/25 bg-indigo-950/15 p-5 sm:p-6">
                    <div className="flex items-center gap-2.5">
                        <FiZap size={18} className="text-indigo-400" />
                        <h2 className="text-lg font-medium">
                            Edit with AI
                        </h2>
                    </div>

                    <p className="text-sm text-zinc-400 mt-1 mb-5">
                        Describe the changes you want. Each AI edit is saved as a new version so your previous versions are never lost.
                    </p>

                    <form onSubmit={handleAiEdit} className="space-y-4">
                        <div>
                            <label className="block text-sm text-zinc-300 mb-2">
                                Edit instructions
                            </label>
                            <textarea
                                rows={3}
                                maxLength={2000}
                                disabled={aiEditing}
                                value={editInstruction}
                                onChange={(e) => {
                                    setEditInstruction(e.target.value);
                                    if (aiStatus !== "loading") {
                                        setAiStatus("idle");
                                        setAiMessage("");
                                    }
                                }}
                                placeholder="e.g. Add a damping slider, change the pendulum bob to gold, and include a phase-space reset button..."
                                className="w-full resize-y rounded-xl border border-white/10 bg-[#0e0e12] px-4 py-3 text-sm text-white placeholder:text-zinc-500 outline-none focus:border-indigo-500 transition disabled:opacity-60"
                            />
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-3">
                            <div className="flex flex-wrap items-center gap-2.5">
                                <div ref={modelMenuRef} className="relative">
                                    <button
                                        type="button"
                                        disabled={aiEditing}
                                        aria-haspopup="listbox"
                                        aria-expanded={modelMenuOpen}
                                        aria-label="Select AI model"
                                        onClick={() => setModelMenuOpen((open) => !open)}
                                        className="h-9 px-3 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-700/80 text-zinc-200 text-xs font-medium inline-flex items-center gap-1.5 transition cursor-pointer disabled:opacity-40 whitespace-nowrap"
                                    >
                                        <span>{activeModelObj.label}</span>
                                        <FiChevronDown
                                            size={14}
                                            className={`text-zinc-400 transition-transform duration-150 ${
                                                modelMenuOpen ? "rotate-180" : ""
                                            }`}
                                        />
                                    </button>

                                    {modelMenuOpen && (
                                        <ul
                                            role="listbox"
                                            aria-label="AI models"
                                            className="absolute left-0 top-[calc(100%+8px)] z-50 w-56 rounded-2xl bg-[#141418] border border-zinc-700/80 shadow-2xl shadow-black/60 p-1.5 backdrop-blur-md"
                                        >
                                            {MODEL_OPTIONS.map((option) => {
                                                const isActive = selectedModel === option.value;
                                                return (
                                                    <li key={option.value} role="none">
                                                        <button
                                                            type="button"
                                                            role="option"
                                                            aria-selected={isActive}
                                                            onClick={() => {
                                                                setSelectedModel(option.value);
                                                                setModelMenuOpen(false);
                                                                if (aiStatus === "error") {
                                                                    setAiStatus("idle");
                                                                    setAiMessage("");
                                                                }
                                                            }}
                                                            className={`w-full px-3 py-2 rounded-xl text-left text-xs font-medium flex items-center justify-between gap-2 transition cursor-pointer ${
                                                                isActive
                                                                    ? "bg-indigo-600/20 text-indigo-300"
                                                                    : "text-zinc-300 hover:bg-zinc-800/80 hover:text-white"
                                                            }`}
                                                        >
                                                            <span>{option.label}</span>
                                                            {isActive && (
                                                                <FiCheck
                                                                    size={14}
                                                                    className="text-indigo-400 shrink-0"
                                                                />
                                                            )}
                                                        </button>
                                                    </li>
                                                );
                                            })}
                                        </ul>
                                    )}
                                </div>

                                <select
                                    value={targetRenderMode}
                                    disabled={aiEditing}
                                    onChange={(e) => setTargetRenderMode(e.target.value)}
                                    aria-label="View mode"
                                    className="h-9 rounded-lg border border-zinc-700/80 bg-zinc-900 px-3 text-xs text-zinc-200 outline-none focus:border-indigo-500 transition disabled:opacity-40"
                                >
                                    <option value="">Keep current view ({formatRenderModeBadge(simulation.renderMode)})</option>
                                    {RENDER_MODE_OPTIONS.map((option) => (
                                        <option key={option.value} value={option.value}>
                                            {option.label}
                                        </option>
                                    ))}
                                </select>
                            </div>

                            <button
                                type="submit"
                                disabled={aiEditing || editInstruction.trim().length < 2}
                                className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2.5 text-sm font-medium text-white transition disabled:opacity-45 cursor-pointer"
                            >
                                {aiEditing ? (
                                    <>
                                        <span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
                                        Updating...
                                    </>
                                ) : (
                                    <>
                                        <FiZap size={15} />
                                        Apply AI Edit
                                    </>
                                )}
                            </button>
                        </div>

                        {aiMessage && (
                            <div
                                className={`rounded-lg border px-4 py-3 text-sm flex flex-wrap items-center justify-between gap-2 ${
                                    aiStatus === "error"
                                        ? "border-red-500/25 bg-red-500/10 text-red-300"
                                        : aiStatus === "success"
                                          ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-300"
                                          : "border-indigo-500/25 bg-indigo-500/10 text-indigo-200"
                                }`}
                            >
                                <span>{aiMessage}</span>
                                {aiStatus === "success" && (
                                    <Link
                                        href={`/simulation/${simulation.slug}`}
                                        className="inline-flex items-center gap-1 underline text-white hover:text-indigo-200 text-xs font-medium"
                                    >
                                        View v{currentVersion}
                                        <FiArrowUpRight size={13} />
                                    </Link>
                                )}
                            </div>
                        )}
                    </form>
                </section>

                {/* Version History Section */}
                <section className="rounded-xl border border-white/10 bg-white/[0.02] p-5 sm:p-6">
                    <div className="flex items-center justify-between gap-3 mb-4">
                        <div className="flex items-center gap-2.5">
                            <FiClock size={17} className="text-zinc-400" />
                            <h2 className="text-lg font-medium">
                                Version history
                            </h2>
                        </div>
                        <span className="text-xs text-zinc-500">
                            {versions.length} {versions.length === 1 ? "version" : "versions"} saved
                        </span>
                    </div>

                    <div className="space-y-2.5">
                        {versions.map((ver) => {
                            const isActive = ver.version === currentVersion;
                            const isRestoring = restoringVersion === ver.version;
                            return (
                                <div
                                    key={ver.version}
                                    className={`rounded-lg border p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 transition ${
                                        isActive
                                            ? "border-indigo-500/40 bg-indigo-500/10"
                                            : "border-white/10 bg-zinc-950/40 hover:border-white/20"
                                    }`}
                                >
                                    <div className="min-w-0 space-y-1">
                                        <div className="flex flex-wrap items-center gap-2">
                                            <span className="text-sm font-semibold text-white">
                                                v{ver.version}
                                            </span>
                                            {isActive && (
                                                <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-indigo-600/30 border border-indigo-400/40 text-indigo-200">
                                                    Active
                                                </span>
                                            )}
                                            <span className="px-2 py-0.5 rounded-full text-[11px] bg-zinc-800 text-zinc-300">
                                                {formatRenderModeBadge(ver.renderMode)}
                                            </span>
                                            {ver.model && (
                                                <span className="text-[11px] text-zinc-400">
                                                    {getModelLabel(ver.model)}
                                                </span>
                                            )}
                                            {ver.createdAt && (
                                                <span className="text-[11px] text-zinc-500">
                                                    {formatTimestamp(ver.createdAt)}
                                                </span>
                                            )}
                                        </div>
                                        <p className="text-xs text-zinc-300 break-words">
                                            {ver.instruction || "Initial version"}
                                        </p>
                                    </div>

                                    {!isActive && (
                                        <button
                                            type="button"
                                            disabled={restoringVersion !== null || aiEditing}
                                            onClick={() => handleRestoreVersion(ver.version)}
                                            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-white/[0.04] hover:bg-white/[0.1] px-3 py-1.5 text-xs font-medium text-zinc-200 transition disabled:opacity-40 cursor-pointer shrink-0"
                                        >
                                            <FiRotateCcw size={13} />
                                            {isRestoring ? "Restoring..." : `Restore v${ver.version}`}
                                        </button>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                </section>

                {/* Metadata Form */}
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
                                    maxLength={500}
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
                            {saving ? "Saving changes..." : "Save details"}
                        </button>
                    </div>
                </form>
            </div>
        </main>
    );
}
