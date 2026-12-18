"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FaPencilAlt, FaCog, FaTrash, FaTimes } from "react-icons/fa";
import { useAuth } from "@/context/AuthContext";
import simulationAPI from "@/lib/simulation";

export default function Dashboard() {
    const { user, accessToken, loading: authLoading, logout } = useAuth();

    const [simulations, setSimulations] = useState([]);
    const [loadingSimulations, setLoadingSimulations] = useState(true);
    const [error, setError] = useState("");

    const [selectedSimulation, setSelectedSimulation] = useState(null);
    const [modal, setModal] = useState("");
    const [visibility, setVisibility] = useState("private");
    const [allowComments, setAllowComments] = useState(true);
    const [savingSettings, setSavingSettings] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [actionError, setActionError] = useState("");

    useEffect(() => {
        if (authLoading) return;

        if (!user || !accessToken) {
            setLoadingSimulations(false);
            return;
        }

        let active = true;

        async function fetchSimulations() {
            try {
                setLoadingSimulations(true);

                const data = await simulationAPI.getMySimulations(accessToken);

                if (active) {
                    setSimulations(data.simulations || []);
                }
            } catch (err) {
                if (active) {
                    setError(
                        err.response?.data?.message ||
                        "Failed to load simulations"
                    );
                }
            } finally {
                if (active) {
                    setLoadingSimulations(false);
                }
            }
        }

        fetchSimulations();

        return () => {
            active = false;
        };
    }, [user, accessToken, authLoading]);

    function openSettings(simulation) {
        setSelectedSimulation(simulation);
        setVisibility(simulation.visibility);
        setAllowComments(simulation.allowComments ?? true);
        setActionError("");
        setModal("settings");
    }

    function openDelete(simulation) {
        setSelectedSimulation(simulation);
        setActionError("");
        setModal("delete");
    }

    function closeModal() {
        if (savingSettings || deleting) return;

        setModal("");
        setSelectedSimulation(null);
        setActionError("");
    }

    async function handleSaveSettings() {
        if (!selectedSimulation) return;

        try {
            setSavingSettings(true);
            setActionError("");

            if (visibility !== selectedSimulation.visibility) {
                await simulationAPI.changeVisibility(
                    selectedSimulation._id,
                    visibility,
                    accessToken
                );
            }

            if (allowComments !== (selectedSimulation.allowComments ?? true)) {
                await simulationAPI.update(
                    selectedSimulation._id,
                    { allowComments },
                    accessToken
                );
            }

            setSimulations((previous) =>
                previous.map((simulation) =>
                    simulation._id === selectedSimulation._id
                        ? { ...simulation, visibility, allowComments }
                        : simulation
                )
            );

            setModal("");
            setSelectedSimulation(null);
        } catch (err) {
            setActionError(
                err.response?.data?.message || "Failed to save settings"
            );
        } finally {
            setSavingSettings(false);
        }
    }

    async function handleDelete() {
        if (!selectedSimulation) return;

        try {
            setDeleting(true);
            setActionError("");

            await simulationAPI.delete(selectedSimulation._id, accessToken);

            setSimulations((previous) =>
                previous.filter(
                    (simulation) => simulation._id !== selectedSimulation._id
                )
            );

            setModal("");
            setSelectedSimulation(null);
        } catch (err) {
            setActionError(
                err.response?.data?.message || "Failed to delete simulation"
            );
        } finally {
            setDeleting(false);
        }
    }

    if (authLoading) {
        return (
            <div className="pt-24 px-4 lg:px-12">
                <div className="h-8 w-48 animate-pulse rounded bg-zinc-800 mb-4" />
                <div className="h-4 w-64 animate-pulse rounded bg-zinc-800 mb-8" />
                <div className="h-40 w-full animate-pulse rounded-xl bg-zinc-800" />
            </div>
        );
    }

    if (!user) {
        return (
            <main className="min-h-screen pt-24 px-4 lg:px-12 text-white">
                <h1 className="text-3xl font-semibold">Dashboard</h1>
                <p className="mt-3 text-zinc-400">
                    You are not logged in
                </p>
                <Link
                    href="/login"
                    className="inline-block mt-5 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm hover:bg-indigo-500 transition"
                >
                    Log in
                </Link>
            </main>
        );
    }

    return (
        <main className="min-h-screen pt-24 pb-12 px-4 lg:px-12 text-white">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div>
                    <h1 className="text-3xl font-semibold">Dashboard</h1>
                    <p className="mt-2 text-sm text-zinc-400">
                        Welcome back, {user.name}
                    </p>
                </div>

                <button
                    onClick={logout}
                    className="w-fit cursor-pointer rounded-lg border border-white/10 px-4 py-2 text-sm text-zinc-300 hover:bg-white/5 transition"
                >
                    Log out
                </button>
            </div>

            <section className="mt-12">
                <div className="flex items-center justify-between mb-5">
                    <div>
                        <h2 className="text-xl font-semibold">Your simulations</h2>
                        <p className="text-sm text-zinc-500 mt-1">
                            Manage and access your saved simulations
                        </p>
                    </div>

                    <span className="text-sm text-zinc-400">
                        {simulations.length} total
                    </span>
                </div>

                {loadingSimulations ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                        {[1, 2, 3, 4].map((item) => (
                            <div
                                key={item}
                                className="h-40 rounded-xl bg-zinc-800/50 animate-pulse"
                            />
                        ))}
                    </div>
                ) : error ? (
                    <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-5 text-sm text-red-400">
                        {error}
                    </div>
                ) : simulations.length === 0 ? (
                    <div className="rounded-xl border border-white/10 bg-white/[0.02] p-8 text-center">
                        <h3 className="font-medium text-zinc-200">
                            No simulations yet
                        </h3>
                        <p className="mt-2 text-sm text-zinc-500">
                            Your created simulations will appear here.
                        </p>
                    </div>
                ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                        {simulations.map((simulation) => (
                            <div
                                key={simulation._id}
                                className="group min-h-40 rounded-xl border-[1.5px] border-white/10 bg-white/[0.02] p-5 hover:border-zinc-600 hover:bg-white/[0.04] transition"
                            >
                                <div className="flex items-center justify-between gap-3">
                                    <div className="flex items-center gap-2">
                                        <span className="text-xs font-bold uppercase tracking-wide text-zinc-400">
                                            {simulation.category}
                                        </span>
                                        <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-400">
                                            {simulation.renderMode === "2d"
                                                ? "2D"
                                                : simulation.renderMode === "3d"
                                                    ? "3D"
                                                    : "2D + 3D"}
                                        </span>
                                    </div>

                                    <span
                                        className={`text-xs ${simulation.visibility === "public"
                                                ? "text-green-400"
                                                : "text-zinc-500"
                                            }`}
                                    >
                                        {simulation.visibility}
                                    </span>
                                </div>

                                <Link
                                    href={`/simulation/${simulation.slug}`}
                                    className="block"
                                >
                                    <h3 className="mt-5 font-medium text-zinc-200 group-hover:text-white">
                                        {simulation.name}
                                    </h3>

                                    <p className="mt-2 text-sm text-zinc-500 line-clamp-2">
                                        {simulation.description}
                                    </p>
                                </Link>

                                <div className="mt-5 flex items-center justify-between gap-3">
                                    <p className="text-xs text-zinc-600">
                                        {simulation.updatedAt
                                            ? `Updated ${new Date(simulation.updatedAt).toLocaleDateString()}`
                                            : "Simulation"}
                                    </p>

                                    <div className="flex items-center gap-1">
                                        <Link
                                            href={`/simulation/${simulation.slug}/edit`}
                                            title="Edit simulation"
                                            aria-label="Edit simulation"
                                            className="p-2 rounded-md text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition"
                                        >
                                            <FaPencilAlt size={13} />
                                        </Link>

                                        <button
                                            type="button"
                                            title="Simulation settings"
                                            aria-label="Simulation settings"
                                            onClick={() => openSettings(simulation)}
                                            className="p-2 rounded-md text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition"
                                        >
                                            <FaCog size={14} />
                                        </button>

                                        <button
                                            type="button"
                                            title="Delete simulation"
                                            aria-label="Delete simulation"
                                            onClick={() => openDelete(simulation)}
                                            className="p-2 rounded-md text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition"
                                        >
                                            <FaTrash size={13} />
                                        </button>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </section>

            {modal === "settings" && selectedSimulation && (
                <div
                    className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4"
                    onClick={closeModal}
                >
                    <div
                        className="w-full max-w-md rounded-xl border border-white/10 bg-[#101014] p-6 shadow-2xl"
                        onClick={(event) => event.stopPropagation()}
                    >
                        <div className="flex items-center justify-between">
                            <h2 className="text-lg font-semibold">
                                Simulation settings
                            </h2>

                            <button
                                onClick={closeModal}
                                disabled={savingSettings}
                                className="p-2 text-zinc-500 hover:text-white transition"
                            >
                                <FaTimes />
                            </button>
                        </div>

                        <p className="mt-1 text-sm text-zinc-500">
                            Manage {selectedSimulation.name}.
                        </p>

                        <div className="mt-6">
                            <label className="block text-sm font-medium text-zinc-300 mb-2">
                                Visibility
                            </label>

                            <select
                                value={visibility}
                                onChange={(event) => setVisibility(event.target.value)}
                                className="w-full rounded-lg border border-white/10 bg-white/[0.04] px-3 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
                            >
                                <option value="private" className="bg-[#101014]">
                                    Private
                                </option>
                                <option value="public" className="bg-[#101014]">
                                    Public
                                </option>
                            </select>

                            <p className="mt-2 text-xs text-zinc-500">
                                Public simulations can be viewed by other users.
                            </p>
                        </div>

                        <div className="mt-6 flex items-center justify-between gap-4">
                            <div>
                                <p className="text-sm font-medium text-zinc-300">
                                    Allow comments
                                </p>
                                <p className="mt-1 text-xs text-zinc-500">
                                    Let visitors comment on this simulation.
                                </p>
                            </div>

                            <button
                                type="button"
                                role="switch"
                                aria-checked={allowComments}
                                onClick={() => setAllowComments((value) => !value)}
                                className={`relative h-6 w-11 shrink-0 rounded-full transition ${allowComments ? "bg-indigo-600" : "bg-zinc-700"
                                    }`}
                            >
                                <span
                                    className={`absolute top-1 h-4 w-4 rounded-full bg-white transition ${allowComments ? "left-6" : "left-1"
                                        }`}
                                />
                            </button>
                        </div>

                        {actionError && (
                            <p className="mt-4 text-sm text-red-400">
                                {actionError}
                            </p>
                        )}

                        <div className="mt-7 flex justify-end gap-3">
                            <button
                                onClick={closeModal}
                                disabled={savingSettings}
                                className="rounded-lg border border-white/10 px-4 py-2 text-sm text-zinc-300 hover:bg-white/5 transition disabled:opacity-50"
                            >
                                Cancel
                            </button>

                            <button
                                onClick={handleSaveSettings}
                                disabled={savingSettings}
                                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 transition disabled:opacity-50"
                            >
                                {savingSettings ? "Saving..." : "Save changes"}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {modal === "delete" && selectedSimulation && (
                <div
                    className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4"
                    onClick={closeModal}
                >
                    <div
                        className="w-full max-w-md rounded-xl border border-white/10 bg-[#101014] p-6 shadow-2xl"
                        onClick={(event) => event.stopPropagation()}
                    >
                        <div className="flex items-center justify-between">
                            <h2 className="text-lg font-semibold">
                                Delete simulation
                            </h2>

                            <button
                                onClick={closeModal}
                                disabled={deleting}
                                className="p-2 text-zinc-500 hover:text-white transition"
                            >
                                <FaTimes />
                            </button>
                        </div>

                        <p className="mt-4 text-sm leading-6 text-zinc-400">
                            Are you sure you want to delete{" "}
                            <span className="font-medium text-white">
                                {selectedSimulation.name}
                            </span>
                            ? This action cannot be undone.
                        </p>

                        {actionError && (
                            <p className="mt-4 text-sm text-red-400">
                                {actionError}
                            </p>
                        )}

                        <div className="mt-7 flex justify-end gap-3">
                            <button
                                onClick={closeModal}
                                disabled={deleting}
                                className="rounded-lg border border-white/10 px-4 py-2 text-sm text-zinc-300 hover:bg-white/5 transition disabled:opacity-50"
                            >
                                Cancel
                            </button>

                            <button
                                onClick={handleDelete}
                                disabled={deleting}
                                className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-500 transition disabled:opacity-50"
                            >
                                {deleting ? "Deleting..." : "Delete"}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </main>
    );
}
