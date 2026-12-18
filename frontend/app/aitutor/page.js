"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
    FiMenu,
    FiPlus,
    FiMessageSquare,
    FiX,
    FiBookOpen,
    FiCode,
    FiBarChart2,
    FiHelpCircle,
} from "react-icons/fi";

import { useSocket } from "@/context/SocketContext";
import AITutorSidebar from "@/components/AITutorSidebar";
import AITutorInput from "@/components/AITutorInput";
import AITutorMessage from "@/components/AITutorMessage";

const MIN_SIDEBAR_WIDTH = 220;
const MAX_SIDEBAR_WIDTH = 400;

const suggestions = [
    {
        title: "Understand a concept",
        description: "Learn difficult concepts step by step",
        prompt: "Explain a difficult concept step by step with examples",
        icon: FiBookOpen,
    },
    {
        title: "Solve a problem",
        description: "Explore different ways to solve a question",
        prompt: "Help me solve a problem using the most suitable approaches",
        icon: FiCode,
    },
    {
        title: "Visualize a topic",
        description: "Understand concepts through graphs and simulations",
        prompt: "Explain a concept using graphs or an interactive visualization",
        icon: FiBarChart2,
    },
    {
        title: "Check my understanding",
        description: "Test your knowledge with guided questions",
        prompt: "Ask me questions to test my understanding of a topic",
        icon: FiHelpCircle,
    },
];

function getId(value) {
    return value?._id || value?.id || value?.chatId || null;
}

function getMessages(value) {
    if (Array.isArray(value)) return value;
    if (Array.isArray(value?.messages)) return value.messages;
    if (Array.isArray(value?.chat?.messages)) return value.chat.messages;
    return [];
}

export default function AITutorPage() {
    const { socket, connected } = useSocket();

    const [chats, setChats] = useState([]);
    const [activeChatId, setActiveChatId] = useState(null);
    const [messages, setMessages] = useState([]);
    const [loading, setLoading] = useState(false);
    const [initialLoading, setInitialLoading] = useState(true);

    const [sidebarOpen, setSidebarOpen] = useState(true);
    const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
    const [sidebarWidth, setSidebarWidth] = useState(270);
    const [resizing, setResizing] = useState(false);

    const resizeRef = useRef(false);
    const messagesEndRef = useRef(null);

    const activeChat = chats.find(
        (chat) => String(getId(chat)) === String(activeChatId)
    );

    const updateChatList = useCallback((chatList) => {
        if (Array.isArray(chatList)) {
            setChats(chatList);
        } else if (Array.isArray(chatList?.chats)) {
            setChats(chatList.chats);
        }
    }, []);

    const loadHistory = useCallback(
        (chatId) => {
            if (!socket || !chatId) return;

            setActiveChatId(chatId);
            setMessages([]);
            setLoading(false);

            socket.emit("ai-chat:history", { chatId });
        },
        [socket]
    );

    const createNewChat = useCallback(() => {
        setActiveChatId(null);
        setMessages([]);
        setLoading(false);
        setMobileSidebarOpen(false);
    }, []);

    const handleSend = useCallback(
        (text, attachments = []) => {
            const message = text.trim();

            if (
                (!message && !attachments.length) ||
                !socket ||
                !connected ||
                loading
            ) {
                return;
            }

            const requestId =
                typeof crypto !== "undefined" && crypto.randomUUID
                    ? crypto.randomUUID()
                    : `${Date.now()}-${Math.random()}`;

            setMessages(previous => [
                ...previous,
                {
                    _id: requestId,
                    role: "user",
                    content: message,
                    attachments: [],
                    createdAt: new Date().toISOString(),
                },
            ]);

            setLoading(true);

            socket.emit("ai-chat:send", {
                chatId: activeChatId,
                message,
                attachments,
                requestId,
            });
        },
        [socket, connected, loading, activeChatId]
    );

    const handleDeleteChat = useCallback(
        (chatId) => {
            if (!socket || !chatId) return;

            socket.emit("ai-chat:delete", { chatId });

            if (String(activeChatId) === String(chatId)) {
                createNewChat();
            }
        },
        [socket, activeChatId, createNewChat]
    );

    useEffect(() => {
        if (!socket) return;

        const handleChatList = (data) => {
            updateChatList(data);
            setInitialLoading(false);
        };

        const handleCreated = (data) => {
            const chat = data?.chat || data;
            const chatId = getId(chat);

            if (!chatId) return;

            setChats((previous) => {
                const exists = previous.some(
                    (item) => String(getId(item)) === String(chatId)
                );

                return exists
                    ? previous.map((item) =>
                        String(getId(item)) === String(chatId)
                            ? chat
                            : item
                    )
                    : [chat, ...previous];
            });

            setActiveChatId(chatId);
            setMessages(getMessages(chat));
            setLoading(false);
            setMobileSidebarOpen(false);
        };

        const handleHistory = (data) => {
            const chat = data?.chat || data;
            const chatId = getId(chat);

            if (chatId && String(chatId) !== String(activeChatId)) {
                return;
            }

            setMessages(getMessages(data));
            setInitialLoading(false);
        };

        const handleStarted = data => {
            setLoading(true);

            if (data?.chatId) {
                setActiveChatId(data.chatId);
            }

            if (data?.message && data?.requestId) {
                setMessages(previous =>
                    previous.map(item =>
                        String(item._id) === String(data.requestId)
                            ? data.message
                            : item
                    )
                );
            }

            if (data?.chatId && data?.title) {
                setChats(previous => {
                    const exists = previous.some(
                        item => String(getId(item)) === String(data.chatId)
                    );

                    if (exists) {
                        return previous.map(item =>
                            String(getId(item)) === String(data.chatId)
                                ? { ...item, title: data.title }
                                : item
                        );
                    }

                    return [
                        {
                            _id: data.chatId,
                            title: data.title,
                            updatedAt: new Date().toISOString(),
                        },
                        ...previous,
                    ];
                });
            }
        };

        const handleCompleted = (data) => {
            const responseMessage =
                data?.message ||
                data?.assistantMessage ||
                data?.response;

            if (responseMessage) {
                setMessages((previous) => {
                    const alreadyExists = previous.some(
                        (item) =>
                            item?._id &&
                            responseMessage?._id &&
                            String(item._id) === String(responseMessage._id)
                    );

                    if (alreadyExists) return previous;

                    return [...previous, responseMessage];
                });
            }

            if (data?.chat) {
                const updatedChat = data.chat;

                setChats((previous) =>
                    previous.map((item) =>
                        String(getId(item)) === String(getId(updatedChat))
                            ? updatedChat
                            : item
                    )
                );
            }

            setLoading(false);
        };

        const handleDeleted = (data) => {
            const deletedId = data?.chatId || data?._id || data?.id;

            if (!deletedId) return;

            setChats((previous) =>
                previous.filter(
                    (chat) => String(getId(chat)) !== String(deletedId)
                )
            );
        };

        const handleListUpdated = (data) => {
            updateChatList(data);
        };

        const handleError = (error) => {
            setLoading(false);

            const errorMessage =
                error?.message || "Something went wrong. Please try again";

            setMessages((previous) => [
                ...previous,
                {
                    role: "assistant",
                    content: errorMessage,
                    isError: true,
                    createdAt: new Date().toISOString(),
                },
            ]);
        };

        socket.on("ai-chat:list", handleChatList);
        socket.on("ai-chat:created", handleCreated);
        socket.on("ai-chat:history", handleHistory);
        socket.on("ai-chat:started", handleStarted);
        socket.on("ai-chat:completed", handleCompleted);
        socket.on("ai-chat:deleted", handleDeleted);
        socket.on("ai-chat:list-updated", handleListUpdated);
        socket.on("ai-chat:error", handleError);

        if (socket.connected) {
            socket.emit("ai-chat:list");
        }

        return () => {
            socket.off("ai-chat:list", handleChatList);
            socket.off("ai-chat:created", handleCreated);
            socket.off("ai-chat:history", handleHistory);
            socket.off("ai-chat:started", handleStarted);
            socket.off("ai-chat:completed", handleCompleted);
            socket.off("ai-chat:deleted", handleDeleted);
            socket.off("ai-chat:list-updated", handleListUpdated);
            socket.off("ai-chat:error", handleError);
        };
    }, [socket, activeChatId, updateChatList]);

    useEffect(() => {
        if (!socket || !connected) return;

        socket.emit("ai-chat:list");
    }, [socket, connected]);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "end",
        });
    }, [messages, loading]);

    useEffect(() => {
        const handlePointerMove = (event) => {
            if (!resizeRef.current) return;

            const nextWidth = Math.min(
                MAX_SIDEBAR_WIDTH,
                Math.max(MIN_SIDEBAR_WIDTH, event.clientX)
            );

            setSidebarWidth(nextWidth);
        };

        const handlePointerUp = () => {
            resizeRef.current = false;
            setResizing(false);
        };

        window.addEventListener("pointermove", handlePointerMove);
        window.addEventListener("pointerup", handlePointerUp);

        return () => {
            window.removeEventListener("pointermove", handlePointerMove);
            window.removeEventListener("pointerup", handlePointerUp);
        };
    }, []);

    const startResizing = (event) => {
        event.preventDefault();
        resizeRef.current = true;
        setResizing(true);
    };

    const selectChat = (chatId) => {
        setMobileSidebarOpen(false);
        loadHistory(chatId);
    };

    return (
        <div className="fixed inset-0 z-40 flex overflow-hidden bg-[#09090b] text-zinc-100">
            <aside
                className={`relative hidden h-full shrink-0 border-r border-white/[0.06] bg-[#111113] transition-[width] duration-200 md:flex ${sidebarOpen ? "flex-col" : "w-[68px] flex-col"
                    }`}
                style={{
                    width: sidebarOpen ? `${sidebarWidth}px` : "68px",
                }}
            >
                <AITutorSidebar
                    chats={chats}
                    activeChatId={activeChatId}
                    onSelect={selectChat}
                    onNewChat={createNewChat}
                    onDelete={handleDeleteChat}
                    collapsed={!sidebarOpen}
                    onToggle={() => setSidebarOpen((value) => !value)}
                />

                {sidebarOpen && (
                    <div
                        onPointerDown={startResizing}
                        className={`absolute right-[-3px] top-0 z-20 h-full w-[6px] cursor-col-resize transition-colors hover:bg-indigo-500/50 ${resizing ? "bg-indigo-500/70" : ""
                            }`}
                    />
                )}
            </aside>

            {mobileSidebarOpen && (
                <div className="fixed inset-0 z-50 flex md:hidden">
                    <div
                        className="absolute inset-0 bg-black/70"
                        onClick={() => setMobileSidebarOpen(false)}
                    />

                    <aside className="relative z-10 flex h-full w-[290px] max-w-[85vw] flex-col border-r border-white/[0.08] bg-[#111113]">
                        <div className="flex items-center justify-end px-3 pt-3">
                            <button
                                onClick={() => setMobileSidebarOpen(false)}
                                className="rounded-lg p-2 text-zinc-400 hover:bg-white/[0.06] hover:text-white"
                            >
                                <FiX size={19} />
                            </button>
                        </div>

                        <AITutorSidebar
                            chats={chats}
                            activeChatId={activeChatId}
                            onSelect={selectChat}
                            onNewChat={createNewChat}
                            onDelete={handleDeleteChat}
                            collapsed={false}
                            onToggle={() => setMobileSidebarOpen(false)}
                        />
                    </aside>
                </div>
            )}

            <main className="relative flex min-w-0 flex-1 flex-col bg-[#09090b]">
                <header className="flex h-[58px] shrink-0 items-center justify-between border-b border-white/[0.06] px-3 sm:px-5">
                    <div className="flex min-w-0 items-center gap-2">
                        <button
                            onClick={() => setMobileSidebarOpen(true)}
                            className="rounded-lg p-2 text-zinc-400 transition hover:bg-white/[0.06] hover:text-white md:hidden"
                            aria-label="Open sidebar"
                        >
                            <FiMenu size={19} />
                        </button>

                        <button
                            onClick={() => setSidebarOpen((value) => !value)}
                            className="hidden rounded-lg p-2 text-zinc-400 transition hover:bg-white/[0.06] hover:text-white md:block"
                            aria-label="Toggle sidebar"
                        >
                            <FiMenu size={19} />
                        </button>

                        <div className="ml-1 min-w-0">
                            <div className="truncate text-sm font-semibold text-zinc-100">
                                {activeChat?.title || "AI Tutor"}
                            </div>
                            <div className="flex items-center gap-1.5 text-[11px] text-zinc-500">
                                <span
                                    className={`h-1.5 w-1.5 rounded-full ${connected
                                        ? "bg-emerald-500"
                                        : "bg-zinc-600"
                                        }`}
                                />
                                {connected ? "Ready to help" : "Connecting..."}
                            </div>
                        </div>
                    </div>

                    <button
                        onClick={createNewChat}
                        className="flex items-center gap-2 rounded-lg border border-white/[0.08] px-3 py-2 text-xs font-medium text-zinc-300 transition hover:border-indigo-500/40 hover:bg-indigo-500/10 hover:text-white"
                    >
                        <FiPlus size={15} />
                        <span className="hidden sm:inline">New chat</span>
                    </button>
                </header>

                <section className="min-h-0 flex-1 overflow-y-auto scrollbar-none">
                    {!activeChatId && messages.length === 0 ? (
                        <div className="mx-auto flex min-h-full w-full max-w-[850px] flex-col justify-center px-5 pb-12 pt-10 sm:px-8">

                            <div className="mb-9 text-center">
                                <h1 className="text-2xl font-semibold tracking-tight text-zinc-100 sm:text-3xl">
                                    What would you like to learn?
                                </h1>
                                <p className="mx-auto mt-3 max-w-md text-sm leading-6 text-zinc-500">
                                    Ask questions, explore concepts, and
                                    understand difficult topics through
                                    explanations and interactive visualizations
                                </p>
                            </div>

                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                                {suggestions.map((item) => {
                                    const Icon = item.icon;
                                    return (
                                        <button
                                            key={item.title}
                                            onClick={() =>
                                                window.dispatchEvent(
                                                    new CustomEvent(
                                                        "aitutor-suggestion",
                                                        {
                                                            detail: item.prompt,
                                                        }
                                                    )
                                                )
                                            }
                                            className="group cursor-pointer rounded-xl border border-white/[0.07] bg-[#111113] p-4 text-left transition hover:border-indigo-500/40 hover:bg-[#15151a]"
                                        >
                                            <div className="mb-3 flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/10 text-sm text-indigo-400 transition group-hover:bg-indigo-500/20">
                                                <Icon size={19} strokeWidth={1.7} />
                                            </div>

                                            <div className="text-sm font-medium text-zinc-200">
                                                {item.title}
                                            </div>

                                            <p className="mt-1 text-xs leading-5 text-zinc-500">
                                                {item.description}
                                            </p>
                                        </button>
                                    )
                                })}
                            </div>
                        </div>
                    ) : (
                        <div className="mx-auto w-full max-w-[800px] px-4 pb-8 pt-7 sm:px-8">
                            {messages.map((message, index) => (
                                <div
                                    key={
                                        message._id ||
                                        message.id ||
                                        `${message.role}-${index}`
                                    }
                                    className="mb-8"
                                >
                                    <AITutorMessage message={message} />
                                </div>
                            ))}

                            {loading && (
                                <div className="mb-8 flex items-center gap-3 text-sm text-zinc-500">
                                    <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-400">
                                        <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-400" />
                                    </div>
                                    <span>Thinking...</span>
                                </div>
                            )}

                            <div ref={messagesEndRef} />
                        </div>
                    )}
                </section>

                <div className="shrink-0 px-3 pb-4 pt-2 sm:px-6 sm:pb-6">
                    <div className="mx-auto w-full max-w-[800px]">
                        <AITutorInput
                            onSend={handleSend}
                            loading={loading || !connected}
                        />
                    </div>
                </div>
            </main>
        </div>
    );
}