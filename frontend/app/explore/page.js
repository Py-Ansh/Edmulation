
"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
    FiArrowRight,
    FiArrowUpRight,
    FiArrowUp,
    FiCheck,
    FiSearch,
    FiSliders,
    FiChevronDown,
    FiChevronLeft,
    FiChevronRight,
    FiClock,
    FiLayers,
    FiPlus,
    FiX,
    FiZap,
} from "react-icons/fi";

import { useAuth } from "@/context/AuthContext";
import simulationAPI from "@/lib/simulation";
import {
    DEFAULT_MODEL,
    MODEL_OPTIONS,
    RENDER_MODE_OPTIONS,
} from "@/lib/models";

const MAX_IMAGE_BASE64_CHARS = 850000;
const RENDER_MODE_STORAGE_KEY = "sim_render_mode";
<<<<<<< HEAD
const RENDER_MODE_OPTIONS = [
    { label: "2D Only", value: "2d", hint: "Fastest • Best for smaller models" },
    { label: "2D + 3D", value: "both", hint: "Synced 3D lab + 2D schematic" },
    { label: "3D Only", value: "3d", hint: "Interactive 3D apparatus" },
];

function getStoredRenderMode() {
    if (typeof window === "undefined") return "both";

    try {
        const saved = window.localStorage.getItem(RENDER_MODE_STORAGE_KEY);
        return saved === "2d" || saved === "both" || saved === "3d"
            ? saved
            : "both";
    } catch {
        return "both";
    }
}

function subscribeToRenderMode(callback) {
    window.addEventListener("storage", callback);
    window.addEventListener("render-mode-change", callback);

    return () => {
        window.removeEventListener("storage", callback);
        window.removeEventListener("render-mode-change", callback);
    };
}

function getDefaultRenderMode() {
    return "both";
}

const MODEL_OPTIONS = [
    { label: "Gemini 4 Hydrogen", value: "gemini-4-hydrogen" },
    { label: "Gemini 3.8 Flash", value: "gemini-3.8-flash" },
    { label: "Gemini 3.6 Flash", value: "gemini-3.6-flash" },
    { label: "Gemini 3 Flash", value: "gemini-3-flash-preview" },
    { label: "Gemini 3.5 Flash-Lite", value: "gemini-3.5-flash-lite" },
];
=======
>>>>>>> 74e2192acb28a6c6a5362f2eded221ae0b7ceb8a
const ALLOWED_IMAGE_TYPES = new Set([
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
]);

function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = () => reject(new Error("Failed to read image"));
        reader.readAsDataURL(file);
    });
}

function loadImageElement(src) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = () => reject(new Error("Failed to decode image"));
        img.src = src;
    });
}

async function prepareUploadImage(file) {
    const originalUrl = await readFileAsDataUrl(file);
    const originalComma = originalUrl.indexOf(",");
    const originalBase64 =
        originalComma !== -1 ? originalUrl.slice(originalComma + 1) : originalUrl;

    if (originalBase64.length <= MAX_IMAGE_BASE64_CHARS) {
        return {
            preview: originalUrl,
            mimeType: file.type,
            data: originalBase64,
            name: file.name,
        };
    }

    const img = await loadImageElement(originalUrl);
    const attempts = [
        { maxSide: 1280, quality: 0.82 },
        { maxSide: 960, quality: 0.72 },
        { maxSide: 720, quality: 0.62 },
    ];

    for (const { maxSide, quality } of attempts) {
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
        const width = Math.max(1, Math.round(img.width * scale));
        const height = Math.max(1, Math.round(img.height * scale));

        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, width, height);

        const compressedUrl = canvas.toDataURL("image/jpeg", quality);
        const commaIdx = compressedUrl.indexOf(",");
        const base64Data =
            commaIdx !== -1 ? compressedUrl.slice(commaIdx + 1) : compressedUrl;

        if (base64Data.length <= MAX_IMAGE_BASE64_CHARS) {
            return {
                preview: compressedUrl,
                mimeType: "image/jpeg",
                data: base64Data,
                name: file.name,
            };
        }
    }

    throw new Error(
        "Image is too large even after compression. Please pick a smaller image."
    );
}

const LIMIT = 12;

const categories = [
    { label: "All simulations", value: "all" },
    { label: "Physics", value: "physics" },
    { label: "Chemistry", value: "chemistry" },
    { label: "Biology", value: "biology" },
    { label: "Mathematics", value: "mathematics" },
    { label: "Other", value: "other" },
];

const sortOptions = [
    { label: "Newest first", value: "newest" },
    { label: "Oldest first", value: "oldest" },
    { label: "Name: A to Z", value: "nameAsc" },
    { label: "Name: Z to A", value: "nameDesc" },
];

const cardGradients = [
    "from-indigo-300 via-violet-300 to-purple-400",
    "from-emerald-200 via-lime-200 to-green-300",
    "from-sky-200 via-cyan-200 to-blue-300",
    "from-orange-200 via-amber-200 to-yellow-300",
    "from-pink-200 via-rose-200 to-red-300",
    "from-violet-200 via-fuchsia-200 to-pink-300",
    "from-teal-200 via-emerald-200 to-green-300",
    "from-blue-200 via-indigo-200 to-violet-300",
];

function CreatorAvatar({ creator }) {
    const [imageError, setImageError] = useState(false);

    const name = creator?.name || "Creator";
    const avatar = creator?.avatar;

    const initials = name
        .split(" ")
        .filter(Boolean)
        .slice(0, 2)
        .map((part) => part[0])
        .join("")
        .toUpperCase();

    return (
        <div className="flex items-center gap-2.5 min-w-0">
            {avatar && !imageError ? (
                <img
                    src={avatar}
                    alt={name}
                    loading="lazy"
                    decoding="async"
                    onError={() => setImageError(true)}
                    className="w-8 h-8 rounded-full object-cover border border-white/10 shrink-0"
                />
            ) : (
                <div className="w-8 h-8 rounded-full bg-indigo-500/20 border border-indigo-400/20 flex items-center justify-center text-[11px] font-semibold text-indigo-300 shrink-0">
                    {initials || "C"}
                </div>
            )}

            <span className="text-sm text-zinc-400 truncate">{name}</span>
        </div>
    );
}

function formatDate(date) {
    if (!date) return "";

    return new Date(date).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
    });
}

function formatRenderModeBadge(mode) {
    if (mode === "2d") return "2D";
    if (mode === "3d") return "3D";
    return "2D + 3D";
}

function SimulationCard({ simulation }) {
    const creator =
        simulation.userId ||
        simulation.creator ||
        {};
    const modeLabel = formatRenderModeBadge(simulation.renderMode);

    return (
        <Link
            href={`/simulation/${simulation.slug}`}
            className="group block min-w-0"
        >
            <div className="min-h-[220px] flex flex-col justify-between rounded-xl bg-[#111113] border border-zinc-800 p-5 transition-colors duration-200 hover:border-zinc-600">

                <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                        <span className="text-xs text-zinc-500 capitalize">
                            {simulation.category || "Other"}
                        </span>
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-400">
                            {modeLabel}
                        </span>
                    </div>

                    <FiArrowUpRight
                        size={17}
                        className="text-zinc-600 group-hover:text-zinc-300"
                    />
                </div>

                <div className="mt-8">
                    <h3 className="text-lg font-medium text-zinc-200 leading-snug line-clamp-2 group-hover:text-white">
                        {simulation.name}
                    </h3>

                    {simulation.description && (
                        <p className="mt-2 text-sm text-zinc-500 leading-relaxed line-clamp-2">
                            {simulation.description}
                        </p>
                    )}
                </div>

                <div className="flex items-center justify-between gap-3 mt-6 pt-4 border-t border-zinc-800/80">
                    <CreatorAvatar creator={creator} />

                    <span className="text-xs text-zinc-600 shrink-0 flex items-center gap-1.5">
                        <FiClock size={12} />
                        {formatDate(
                            simulation.publishedAt || simulation.createdAt
                        )}
                    </span>
                </div>
            </div>
        </Link>
    );
}

function SimulationCardSkeleton() {
    return (
        <div>
            <div className="h-[210px] sm:h-[220px] rounded-xl bg-[#111113] border border-zinc-800 p-5 animate-pulse">
                <div className="h-3 w-16 rounded bg-zinc-800" />
                <div className="mt-24 space-y-3">
                    <div className="h-5 w-3/4 rounded bg-zinc-800" />
                    <div className="h-3 w-full rounded bg-zinc-800" />
                    <div className="h-3 w-2/3 rounded bg-zinc-800" />
                </div>
            </div>

            <div className="flex items-center gap-3 mt-3 px-1">
                <div className="w-8 h-8 rounded-full bg-zinc-800 animate-pulse" />
                <div className="h-3 w-24 rounded bg-zinc-800 animate-pulse" />
            </div>
        </div>
    );
}

export default function DiscoverPage() {
    const router = useRouter();
    const { user, accessToken, loading: authLoading, refreshAccessToken } = useAuth();

    const [simulations, setSimulations] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const [searchInput, setSearchInput] = useState("");
    const [search, setSearch] = useState("");
    const [category, setCategory] = useState("all");
    const [sort, setSort] = useState("newest");

    const [page, setPage] = useState(1);
    const [pagination, setPagination] = useState({
        total: 0,
        totalPages: 1,
        hasMore: false,
    });

    const [generationPrompt, setGenerationPrompt] = useState("");
<<<<<<< HEAD
    const [selectedModel, setSelectedModel] = useState("gemini-3.8-flash");
    const renderMode = useSyncExternalStore(
        subscribeToRenderMode,
        getStoredRenderMode,
        getDefaultRenderMode
    );
=======
    const [selectedModel, setSelectedModel] = useState(DEFAULT_MODEL);
    const [modelMenuOpen, setModelMenuOpen] = useState(false);
    const [renderMode, setRenderMode] = useState("both");
>>>>>>> 74e2192acb28a6c6a5362f2eded221ae0b7ceb8a
    const [selectedImage, setSelectedImage] = useState(null);
    const [generationMessage, setGenerationMessage] = useState("");
    const [generationStatus, setGenerationStatus] = useState("idle");
    const [generating, setGenerating] = useState(false);

    const requestId = useRef(0);
    const imageInputRef = useRef(null);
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

    const handleSelectRenderMode = (mode) => {
        try {
            window.localStorage.setItem(RENDER_MODE_STORAGE_KEY, mode);
        } catch {
            // ignore storage errors
        }
        window.dispatchEvent(new Event("render-mode-change"));
    };

    // Debounce search
    useEffect(() => {
        const timeout = setTimeout(() => {
            setSearch(searchInput.trim());
            setPage(1);
        }, 350);

        return () => clearTimeout(timeout);
    }, [searchInput]);

    // Fetch public simulations
    const fetchSimulations = useCallback(async (currentRequest) => {
        setLoading(true);
        setError("");

        try {
            const response = await simulationAPI.getAll({
                page,
                limit: LIMIT,
                search,
                category: category === "all" ? "" : category,
                sort,
            });

            if (currentRequest !== requestId.current) return;

            setSimulations(response.simulations || []);
            setPagination(
                response.pagination || {
                    total: 0,
                    totalPages: 1,
                    hasMore: false,
                }
            );
        } catch (err) {
            if (currentRequest !== requestId.current) return;

            console.error("Discover fetch error:", err);
            setError(
                err.response?.data?.message ||
                "Unable to load simulations. Please try again."
            );
        } finally {
            if (currentRequest === requestId.current) {
                setLoading(false);
            }
        }
    }, [page, search, category, sort]);

    useEffect(() => {
        const currentRequest = ++requestId.current;
        const timeout = window.setTimeout(() => {
            void fetchSimulations(currentRequest);
        }, 0);

        return () => {
            window.clearTimeout(timeout);
        };
    }, [fetchSimulations]);

    const handleImageSelect = async (e) => {
        const file = e.target.files?.[0];
        e.target.value = "";

        if (!file) return;

        if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
            setGenerationStatus("error");
            setGenerationMessage(
                "Please select a valid PNG, JPEG, WEBP, or GIF image."
            );
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            setGenerationStatus("error");
            setGenerationMessage("Image must be smaller than 10 MB.");
            return;
        }

        try {
            const prepared = await prepareUploadImage(file);
            setSelectedImage(prepared);
            setGenerationStatus("idle");
            setGenerationMessage("");
        } catch (err) {
            setGenerationStatus("error");
            setGenerationMessage(err.message || "Failed to load selected image.");
        }
    };

    const removeSelectedImage = () => {
        setSelectedImage(null);
    };

    const handleGenerateSimulation = async (e) => {
        e.preventDefault();

        const prompt = generationPrompt.trim();

        if ((!prompt && !selectedImage) || generating || authLoading) return;

        if (prompt.length > 300) {
            setGenerationStatus("error");
            setGenerationMessage("Prompt must be 300 characters or fewer.");
            return;
        }

        let token = accessToken;
        if (!token) {
            token = await refreshAccessToken();
        }

        if (!token) {
            setGenerationStatus("auth");
            setGenerationMessage(
                "Please log in to generate and save a simulation."
            );
            return;
        }

        const selectedModelLabel =
            MODEL_OPTIONS.find((item) => item.value === selectedModel)?.label ||
            selectedModel;

        setGenerating(true);
        setGenerationStatus("loading");
        setGenerationMessage(
            "Generating Your Simulation... This can take few minutes"
        );

        const payload = {
            prompt,
            model: selectedModel,
            render_mode: renderMode,
            ...(selectedImage
                ? {
                      image: {
                          mimeType: selectedImage.mimeType,
                          data: selectedImage.data,
                      },
                  }
                : {}),
        };

        try {
            let data;
            try {
                data = await simulationAPI.generate(payload, token);
            } catch (err) {
                if (err.response?.status === 401) {
                    const refreshed = await refreshAccessToken();
                    if (!refreshed) {
                        throw err;
                    }
                    data = await simulationAPI.generate(payload, refreshed);
                } else {
                    throw err;
                }
            }

            const slug = data?.simulation?.slug;
            if (!slug) {
                throw new Error("Generated simulation did not return a link.");
            }

            setGenerationPrompt("");
            setSelectedImage(null);
            setGenerationStatus("idle");
            setGenerationMessage("");
            router.push(`/simulation/${slug}`);
        } catch (err) {
            console.error("Generation error:", err);
            if (err.response?.status === 401) {
                setGenerationStatus("auth");
                setGenerationMessage(
                    "Your session expired. Please log in to generate simulations."
                );
            } else if (err.response?.status === 503) {
                setGenerationStatus("error");
                setGenerationMessage(
                    `${selectedModelLabel} is unavailable across all API keys right now (503). Please choose another model from the dropdown and try again.`
                );
            } else {
                setGenerationStatus("error");
                setGenerationMessage(
                    err.response?.data?.message ||
                        err.message ||
                        "Something went wrong while generating the simulation. Please try again."
                );
            }
        } finally {
            setGenerating(false);
        }
    };

    const clearFilters = () => {
        setSearchInput("");
        setSearch("");
        setCategory("all");
        setSort("newest");
        setPage(1);
    };

    return (
        <main className="min-h-screen bg-[#09090b] text-white">
            <div className="max-w-[1400px] mx-auto px-5 sm:px-8 lg:px-12 py-12 sm:py-16">
                <section className="relative mb-16 sm:mb-20">
                    <div className="absolute -top-20 left-1/2 -translate-x-1/2 w-[500px] h-[300px] bg-indigo-600/15 blur-[120px] rounded-full pointer-events-none" />

                    <div className="relative max-w-3xl mx-auto text-center mt-16">

                        <h1 className="text-3xl sm:text-4xl lg:text-[46px] font-semibold tracking-tight leading-tight">
                            Can&apos;t find the required simulation?
                        </h1>

                        <p className="text-zinc-400 text-sm sm:text-base mt-3">
                            Write a prompt to make a simulation
                        </p>

                        <form
                            onSubmit={handleGenerateSimulation}
                            className="mt-8"
                        >
                            <input
                                ref={imageInputRef}
                                type="file"
                                accept="image/png,image/jpeg,image/webp,image/gif"
                                onChange={handleImageSelect}
                                className="hidden"
                            />

                            <div className="relative rounded-full p-[2px]">
                                <div className="prompt-border">
                                    <div className="absolute inset-[2px] rounded-full bg-[#111113]" />
                                </div>

                                <div className="relative z-20 flex items-center gap-2 p-2 pl-3 sm:pl-4 rounded-full bg-[#111113] border border-zinc-800 focus-within:border-zinc-700 transition-colors">
                                    <button
                                        type="button"
                                        onClick={() => imageInputRef.current?.click()}
                                        disabled={generating}
                                        className="w-10 h-10 shrink-0 rounded-full text-zinc-400 hover:text-white hover:bg-zinc-800 disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center transition-colors"
                                        aria-label="Attach reference image"
                                        title="Attach reference image"
                                    >
                                        <FiPlus size={21} />
                                    </button>

                                    <input
                                        type="text"
                                        value={generationPrompt}
                                        maxLength={300}
                                        disabled={generating}
                                        onChange={(e) => {
                                            setGenerationPrompt(e.target.value);
                                            if (generationStatus !== "loading") {
                                                setGenerationStatus("idle");
                                                setGenerationMessage("");
                                            }
                                        }}
                                        placeholder="Describe the simulation you want to create..."
                                        className="w-full min-w-0 bg-transparent outline-none text-white placeholder:text-zinc-500 text-sm sm:text-base py-3 disabled:opacity-60"
                                    />

                                    <div ref={modelMenuRef} className="relative shrink-0">
                                        <button
                                            type="button"
                                            disabled={generating}
                                            aria-haspopup="listbox"
                                            aria-expanded={modelMenuOpen}
                                            aria-label="Select AI model"
                                            title={
                                                MODEL_OPTIONS.find((item) => item.value === selectedModel)
                                                    ?.label || "Select AI model"
                                            }
                                            onClick={() => setModelMenuOpen((open) => !open)}
                                            className="h-9 px-3 rounded-full bg-zinc-900 hover:bg-zinc-800 border border-zinc-700/80 text-zinc-200 text-xs font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed whitespace-nowrap"
                                        >
                                            <span>
                                                {MODEL_OPTIONS.find((item) => item.value === selectedModel)
                                                    ?.shortLabel || "Model"}
                                            </span>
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
                                                className="absolute right-0 top-[calc(100%+10px)] z-50 w-56 rounded-2xl bg-[#141418] border border-zinc-700/80 shadow-2xl shadow-black/60 p-1.5 backdrop-blur-md"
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
                                                                    if (generationStatus === "error") {
                                                                        setGenerationStatus("idle");
                                                                        setGenerationMessage("");
                                                                    }
                                                                }}
                                                                className={`w-full px-3 py-2 rounded-xl text-left text-xs font-medium flex items-center justify-between gap-2 transition-colors cursor-pointer ${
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

                                    <button
                                        type="submit"
                                        disabled={(!generationPrompt.trim() && !selectedImage) || generating || authLoading}
                                        className="w-11 h-11 shrink-0 rounded-full bg-indigo-600 hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed text-white flex items-center justify-center transition-colors"
                                        aria-label="Generate simulation"
                                    >
                                        {generating ? (
                                            <span className="w-5 h-5 border-2 border-white/40 border-t-white rounded-full animate-spin" />
                                        ) : (
                                            <FiArrowUp size={21} />
                                        )}
                                    </button>
                                </div>
                            </div>

                            <div className="mt-4 flex flex-col items-center gap-1.5">
                                <div
                                    className="inline-flex items-center p-1 rounded-full bg-zinc-900/90 border border-zinc-800 gap-1"
                                    role="group"
                                    aria-label="Simulation render mode"
                                >
                                    {RENDER_MODE_OPTIONS.map((option) => {
                                        const isActive = renderMode === option.value;
                                        return (
                                            <button
                                                key={option.value}
                                                type="button"
                                                disabled={generating}
                                                title={option.hint}
                                                onClick={() => handleSelectRenderMode(option.value)}
                                                className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
                                                    isActive
                                                        ? "bg-indigo-600 text-white shadow-sm"
                                                        : "text-zinc-400 hover:text-zinc-200"
                                                }`}
                                            >
                                                {option.label}
                                            </button>
                                        );
                                    })}
                                </div>
                                <span className="text-[11px] text-zinc-500">
                                    {RENDER_MODE_OPTIONS.find((item) => item.value === renderMode)?.hint}
                                </span>
                            </div>

                            {selectedImage && (
                                <div className="mt-4 inline-flex items-center gap-3 px-3 py-2 rounded-xl bg-zinc-900 border border-zinc-800">
                                    <img
                                        src={selectedImage.preview}
                                        alt={selectedImage.name}
                                        className="w-10 h-10 rounded-lg object-cover border border-zinc-700"
                                    />
                                    <span className="text-xs text-zinc-300 max-w-[200px] truncate">
                                        {selectedImage.name}
                                    </span>
                                    <button
                                        type="button"
                                        onClick={removeSelectedImage}
                                        disabled={generating}
                                        className="w-6 h-6 rounded-full bg-zinc-800 hover:bg-red-500/80 text-zinc-300 hover:text-white flex items-center justify-center transition-colors disabled:opacity-40"
                                        aria-label="Remove attached image"
                                    >
                                        <FiX size={13} />
                                    </button>
                                </div>
                            )}

                            {generationMessage && (
                                <p
                                    className={`text-xs mt-3 ${
                                        generationStatus === "error" || generationStatus === "auth"
                                            ? "text-red-400"
                                            : "text-zinc-400"
                                    }`}
                                >
                                    {generationMessage}{" "}
                                    {generationStatus === "auth" && (
                                        <Link
                                            href="/login"
                                            className="underline text-indigo-400 hover:text-indigo-300"
                                        >
                                            Log in here
                                        </Link>
                                    )}
                                </p>
                            )}
                        </form>

                        <p className="text-[11px] text-zinc-500 mt-4">
                            Describe a concept, experiment, or real-world phenomenon
                        </p>
                    </div>
                </section>

                <section>
                    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-5 mb-8">
                        <div>

                            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">
                                Discover simulations
                            </h2>

                            <p className="text-sm text-zinc-500 mt-2">
                                Explore interactive experiences created by the community.
                            </p>
                        </div>

                        {!loading && (
                            <span className="text-xs text-zinc-500">
                                {pagination.total} {pagination.total === 1 ? "simulation" : "simulations"}
                            </span>
                        )}
                    </div>

                    {/* Search and filters */}
                    <div className="flex flex-col lg:flex-row gap-3 mb-8">
                        <div className="relative flex-1">
                            <FiSearch
                                size={17}
                                className="absolute left-4 top-1/2 -translate-y-1/2 text-zinc-500"
                            />

                            <input
                                type="text"
                                value={searchInput}
                                onChange={(e) => setSearchInput(e.target.value)}
                                placeholder="Search simulations..."
                                className="w-full h-12 pl-11 pr-4 rounded-xl bg-zinc-900 border border-zinc-800 text-sm text-white placeholder:text-zinc-600 outline-none focus:border-indigo-500/60 transition-colors"
                            />
                        </div>

                        <div className="flex flex-col sm:flex-row gap-3">
                            <div className="relative flex-1 sm:w-48">
                                <FiSliders
                                    size={15}
                                    className="absolute left-4 top-1/2 -translate-y-1/2 text-zinc-500 pointer-events-none"
                                />

                                <select
                                    value={category}
                                    onChange={(e) => {
                                        setCategory(e.target.value);
                                        setPage(1);
                                    }}
                                    className="appearance-none w-full h-12 pl-10 pr-10 rounded-xl bg-zinc-900 border border-zinc-800 text-sm text-zinc-300 outline-none focus:border-indigo-500/60 cursor-pointer"
                                >
                                    {categories.map((item) => (
                                        <option key={item.value} value={item.value}>
                                            {item.label}
                                        </option>
                                    ))}
                                </select>

                                <FiChevronDown
                                    size={15}
                                    className="absolute right-4 top-1/2 -translate-y-1/2 text-zinc-500 pointer-events-none"
                                />
                            </div>

                            <div className="relative flex-1 sm:w-48">
                                <select
                                    value={sort}
                                    onChange={(e) => {
                                        setSort(e.target.value);
                                        setPage(1);
                                    }}
                                    className="appearance-none w-full h-12 px-4 pr-10 rounded-xl bg-zinc-900 border border-zinc-800 text-sm text-zinc-300 outline-none focus:border-indigo-500/60 cursor-pointer"
                                >
                                    {sortOptions.map((item) => (
                                        <option key={item.value} value={item.value}>
                                            {item.label}
                                        </option>
                                    ))}
                                </select>

                                <FiChevronDown
                                    size={15}
                                    className="absolute right-4 top-1/2 -translate-y-1/2 text-zinc-500 pointer-events-none"
                                />
                            </div>
                        </div>
                    </div>

                    {loading ? (
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-x-5 gap-y-8">
                            {Array.from({ length: 8 }).map((_, index) => (
                                <SimulationCardSkeleton key={index} />
                            ))}
                        </div>
                    ) : error ? (
                        <div className="py-20 text-center border border-zinc-800 rounded-2xl">
                            <p className="text-sm text-zinc-400">{error}</p>

                            <button
                                onClick={fetchSimulations}
                                className="mt-5 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-sm font-medium transition-colors"
                            >
                                Try again
                            </button>
                        </div>
                    ) : simulations.length === 0 ? (
                        <div className="py-24 text-center border border-zinc-800 border-dashed rounded-2xl">
                            <div className="w-12 h-12 mx-auto rounded-xl bg-zinc-900 border border-zinc-800 flex items-center justify-center text-zinc-500">
                                <FiSearch size={20} />
                            </div>

                            <h3 className="text-lg font-medium mt-5">
                                No simulations found
                            </h3>

                            <p className="text-sm text-zinc-500 mt-2 max-w-sm mx-auto">
                                We couldn&apos;t find any simulations matching your search. Try changing your filters or search terms.
                            </p>

                            <button
                                onClick={clearFilters}
                                className="mt-6 text-sm text-indigo-400 hover:text-indigo-300 transition-colors"
                            >
                                Clear filters
                            </button>
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-x-5 gap-y-9">
                            {simulations.map((simulation, index) => (
                                <SimulationCard
                                    key={simulation._id}
                                    simulation={simulation}
                                    index={index}
                                />
                            ))}
                        </div>
                    )}

                    {!loading && !error && simulations.length > 0 && (
                        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mt-12 pt-6 border-t border-zinc-800">
                            <p className="text-xs text-zinc-500">
                                Page {page} of {Math.max(pagination.totalPages || 1, 1)}
                            </p>

                            <div className="flex items-center gap-2">
                                <button
                                    onClick={() => setPage((current) => Math.max(1, current - 1))}
                                    disabled={page <= 1}
                                    className="w-10 h-10 rounded-lg border border-zinc-800 flex items-center justify-center text-zinc-400 hover:bg-zinc-900 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                                    aria-label="Previous page"
                                >
                                    <FiChevronLeft size={18} />
                                </button>

                                <span className="text-sm text-zinc-400 px-2">
                                    {page}
                                </span>

                                <button
                                    onClick={() => setPage((current) => current + 1)}
                                    disabled={!pagination.hasMore}
                                    className="w-10 h-10 rounded-lg border border-zinc-800 flex items-center justify-center text-zinc-400 hover:bg-zinc-900 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                                    aria-label="Next page"
                                >
                                    <FiChevronRight size={18} />
                                </button>
                            </div>
                        </div>
                    )}
                </section>
            </div>
        </main>
    );
}
