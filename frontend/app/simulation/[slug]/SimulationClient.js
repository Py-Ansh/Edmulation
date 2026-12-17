"use client";

import { memo, useCallback, useEffect, useRef, useState } from "react";

import SidebarChat from "@/components/SidebarChat";
import simulationAPI from "@/lib/simulation";
import { useAuth } from "@/context/AuthContext";
import Crystal from "@/components/Crystal";

const MemoizedSidebarChat = memo(SidebarChat);

export default function SimulationClient({ slug }) {
    const { accessToken, loading: authLoading, user } = useAuth();

    const [simulation, setSimulation] = useState(null);
    const [loading, setLoading] = useState(true);
    const [iframeLoaded, setIframeLoaded] = useState(false);
    const [iframeReady, setIframeReady] = useState(false);
    const [error, setError] = useState("");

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
                    className="h-full min-w-0 relative overflow-auto scrollbar-none"
                    style={{ width: "60%" }}
                >
                    {iframeReady && (
                        <iframe
                            srcDoc={simulation.htmlContent}
                            title={simulation.name}
                            className="w-full min-w-[700px] md:min-w-0 h-full border-0"
                            sandbox="allow-scripts"
                            loading="lazy"
                            onLoad={() => setIframeLoaded(true)}
                        />
                    )}
                </div>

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

                <div
                    ref={sidebarPaneRef}
                    className="h-full min-w-0 overflow-hidden [&>div]:!w-full"
                    style={{ width: "calc(40% - 8px)" }}
                >
                    <MemoizedSidebarChat slug={slug} />
                </div>

            </div>
        </div>
    );
}
