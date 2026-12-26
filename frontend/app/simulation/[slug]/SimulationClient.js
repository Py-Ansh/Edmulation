"use client";

import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { FiEdit2, FiMessageSquare } from "react-icons/fi";

import SidebarChat from "@/components/SidebarChat";
import simulationAPI from "@/lib/simulation";
import { useAuth } from "@/context/AuthContext";
import Crystal from "@/components/Crystal";

const MemoizedSidebarChat = memo(SidebarChat);

const RESPONSIVE_IFRAME_STYLE = `
<style id="edmulation-responsive-fix">
  *, *::before, *::after { box-sizing: border-box; }
  html, body { max-width: 100% !important; overflow-x: hidden !important; }
  .app-layout, .workspace { max-width: 100% !important; }
  .viewport-stage { height: clamp(320px, 58vh, 540px) !important; min-height: 280px !important; max-width: 100% !important; }
  .telemetry-hud, .hud-overlay, #telemetry-hud {
    position: static !important;
    top: auto !important;
    left: auto !important;
    right: auto !important;
    bottom: auto !important;
    width: 100% !important;
    max-width: 100% !important;
    margin-top: 4px;
  }
  .telemetry-hud .hud-grid, .hud-overlay .hud-grid {
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)) !important;
  }
  .katex-display { max-width: 100%; overflow-x: auto; overflow-y: hidden; }
  @media (max-width: 1000px) {
    .app-layout, .workspace { grid-template-columns: 1fr !important; }
  }
</style>
`;

const UNCLUTTER_VIEWPORT_SCRIPT = `
<script id="edmulation-unclutter-stage">
(function () {
  function relocateOverlays() {
    var stages = document.querySelectorAll('.viewport-stage');
    stages.forEach(function (stage) {
      var overlays = stage.querySelectorAll('.telemetry-hud, .hud-overlay, #telemetry-hud');
      for (var i = overlays.length - 1; i >= 0; i--) {
        stage.insertAdjacentElement('afterend', overlays[i]);
      }
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', relocateOverlays);
  } else {
    relocateOverlays();
  }
})();
</script>
`;

function withResponsiveFix(html) {
    if (!html) return html;
    let out = /<\/head>/i.test(html)
        ? html.replace(/<\/head>/i, `${RESPONSIVE_IFRAME_STYLE}</head>`)
        : `${RESPONSIVE_IFRAME_STYLE}${html}`;

    if (/<\/body>/i.test(out)) {
        out = out.replace(/<\/body>/i, `${UNCLUTTER_VIEWPORT_SCRIPT}</body>`);
    } else {
        out = `${out}${UNCLUTTER_VIEWPORT_SCRIPT}`;
    }
    return out;
}

export default function SimulationClient({ slug }) {
    const { accessToken, loading: authLoading, user } = useAuth();

    const [simulation, setSimulation] = useState(null);
    const [loading, setLoading] = useState(true);
    const [iframeLoaded, setIframeLoaded] = useState(false);
    const [iframeReady, setIframeReady] = useState(false);
    const [chatOpen, setChatOpen] = useState(false);
    const [panelWidth, setPanelWidth] = useState(60);
    const [error, setError] = useState("");

    const responsiveHtml = useMemo(
        () => withResponsiveFix(simulation?.htmlContent),
        [simulation?.htmlContent]
    );

    const containerRef = useRef(null);
    const simulationPaneRef = useRef(null);
    const sidebarPaneRef = useRef(null);

    const isDragging = useRef(false);
    const dragFrame = useRef(null);
    const pendingWidth = useRef(60);
    const containerRect = useRef(null);

    useEffect(() => {
        if (authLoading) return;

        let active = true;

        async function fetchSimulation() {
            setLoading(true);
            setIframeLoaded(false);
            setIframeReady(false);
            setError("");

            try {
                const data = await simulationAPI.getBySlug(
                    slug,
                    accessToken
                );

                if (active) {
                    setSimulation(data.simulation);
                }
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

    useEffect(() => {
        if (!simulation || loading) return;

        let timeoutId;

        if ("requestIdleCallback" in window) {
            const idleId = window.requestIdleCallback(() => {
                setIframeReady(true);
            }, { timeout: 1000 });

            return () => {
                window.cancelIdleCallback(idleId);
            };
        }

        timeoutId = setTimeout(() => {
            setIframeReady(true);
        }, 100);

        return () => clearTimeout(timeoutId);
    }, [simulation, loading]);

    const updatePanelWidths = useCallback((width) => {
        if (simulationPaneRef.current) {
            simulationPaneRef.current.style.width = `${width}%`;
        }

        if (sidebarPaneRef.current) {
            sidebarPaneRef.current.style.width =
                `calc(${100 - width}% - 8px)`;
        }
    }, []);

    const scheduleWidthUpdate = useCallback(() => {
        if (dragFrame.current !== null) return;

        dragFrame.current = requestAnimationFrame(() => {
            updatePanelWidths(pendingWidth.current);
            dragFrame.current = null;
        });
    }, [updatePanelWidths]);

    function handleDragStart(event) {
        event.preventDefault();

        if (!containerRef.current) return;

        isDragging.current = true;

        containerRect.current =
            containerRef.current.getBoundingClientRect();

        event.currentTarget.setPointerCapture(event.pointerId);

        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";
    }

    function handleDrag(event) {
        if (!isDragging.current || !containerRect.current) return;

        const position = event.clientX - containerRect.current.left;

        const percentage =
            (position / containerRect.current.width) * 100;

        pendingWidth.current = Math.min(
            85,
            Math.max(40, percentage)
        );

        scheduleWidthUpdate();
    }

    function handleDragEnd(event) {
        if (!isDragging.current) return;

        if (containerRect.current) {
            const position = event.clientX - containerRect.current.left;

            pendingWidth.current = Math.min(
                85,
                Math.max(
                    40,
                    (position / containerRect.current.width) * 100
                )
            );
        }

        isDragging.current = false;
        containerRect.current = null;

        if (dragFrame.current !== null) {
            cancelAnimationFrame(dragFrame.current);
            dragFrame.current = null;
        }

        setPanelWidth(pendingWidth.current);
        updatePanelWidths(pendingWidth.current);

        if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
        }

        document.body.style.cursor = "";
        document.body.style.userSelect = "";
    }

    useEffect(() => {
        return () => {
            if (dragFrame.current !== null) {
                cancelAnimationFrame(dragFrame.current);
            }

            document.body.style.cursor = "";
            document.body.style.userSelect = "";
        };
    }, []);

    if (authLoading || loading) {
        return (
            <div className="fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-black">
                <div className="crystal-container flex items-center justify-center">
                    <Crystal size={15} />
                </div>

                <p className="mt-24 pl-6 text-xl font-semibold text-white">
                    Loading<span className="inline-block w-8 text-left animate-loading-dots"></span>
                </p>
            </div>
        );
    }

    if (error || !simulation) {
        return (
            <div className="pt-20 text-center text-red-400">
                {error || "Simulation not found"}
            </div>
        );
    }

    return (
        <div className="pt-15 pb-2 relative w-full h-[calc(100vh-0rem)] overflow-hidden">

            {!iframeLoaded && (
                <div className="fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-black">
                    <div className="crystal-container flex items-center justify-center">
                        <Crystal size={15} />
                    </div>

                    <p className="mt-24 pl-6 text-xl font-semibold text-white">
                        Loading<span className="inline-block w-8 text-left animate-loading-dots"></span>
                    </p>
                </div>
            )}

            <div
                ref={containerRef}
                className="w-full h-full flex"
            >

                <div
                    ref={simulationPaneRef}
                    className="h-full min-w-0 relative overflow-y-auto overflow-x-hidden scrollbar-none"
                    style={{ width: chatOpen ? `${panelWidth}%` : "100%" }}
                >
                    {iframeReady && (
                        <iframe
                            srcDoc={responsiveHtml}
                            title={simulation.name}
                            className="w-full h-full border-0"
                            sandbox="allow-scripts"
                            loading="lazy"
                            onLoad={() => setIframeLoaded(true)}
                        />
                    )}
                </div>

                {chatOpen && (
                    <div
                        onPointerDown={handleDragStart}
                        onPointerMove={handleDrag}
                        onPointerUp={handleDragEnd}
                        onPointerCancel={handleDragEnd}
                        className="hidden md:flex w-2 shrink-0 items-center justify-center cursor-col-resize group z-20"
                    >
                        <div className="w-[3px] h-full bg-zinc-800 group-hover:bg-violet-500 group-active:bg-violet-500 transition-colors rounded-full" />

                        <div className="absolute flex items-center justify-center w-4 h-10 rounded-md bg-zinc-800 border border-zinc-700 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                            <div className="flex gap-[2px]">
                                <div className="w-[2px] h-3 bg-zinc-400 rounded-full" />
                                <div className="w-[2px] h-3 bg-zinc-400 rounded-full" />
                            </div>
                        </div>
                    </div>
                )}

                <div
                    ref={sidebarPaneRef}
                    className={
                        chatOpen
                            ? "h-full min-w-0 overflow-hidden [&>div]:!w-full"
                            : "hidden"
                    }
                    style={
                        chatOpen
                            ? { width: `calc(${100 - panelWidth}% - 8px)` }
                            : undefined
                    }
                >
                    <MemoizedSidebarChat
                        key={slug}
                        slug={slug}
                        onClose={() => setChatOpen(false)}
                    />
                </div>

                {!chatOpen && (
                    <div className="fixed right-0 top-1/2 -translate-y-1/2 z-30 flex flex-col gap-2">
                        {Boolean(
                            user?.id &&
                            (simulation.userId?._id || simulation.userId) &&
                            String(user.id) === String(simulation.userId?._id || simulation.userId)
                        ) && (
                            <Link
                                href={`/simulation/${slug}/edit`}
                                className="flex flex-col items-center gap-2 rounded-l-xl bg-zinc-900/90 hover:bg-zinc-800 text-zinc-200 hover:text-white px-2.5 py-3 border border-r-0 border-zinc-700/80 shadow-xl backdrop-blur-md transition-all group"
                                aria-label="Edit simulation"
                                title={`Edit simulation (v${simulation.currentVersion || 1})`}
                            >
                                <FiEdit2 size={14} className="text-zinc-400 group-hover:text-white transition-colors" />
                                <span className="text-[10px] font-medium tracking-wider uppercase [writing-mode:vertical-rl] rotate-180">
                                    Edit v{simulation.currentVersion || 1}
                                </span>
                            </Link>
                        )}
                        <button
                            type="button"
                            onClick={() => setChatOpen(true)}
                            className="flex flex-col items-center gap-2 rounded-l-xl bg-zinc-900/90 hover:bg-indigo-600 text-zinc-200 hover:text-white px-2.5 py-4 border border-r-0 border-zinc-700/80 hover:border-indigo-400/50 shadow-xl backdrop-blur-md transition-all cursor-pointer group"
                            aria-label="Ask AI"
                            title="Open AI Assistant"
                        >
                            <FiMessageSquare size={15} className="text-indigo-400 group-hover:text-white transition-colors" />
                            <span className="text-[11px] font-medium tracking-wider uppercase [writing-mode:vertical-rl] rotate-180">
                                Ask AI
                            </span>
                        </button>
                    </div>
                )}

            </div>
        </div>
    );
}
