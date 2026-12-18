"use client";

import { useMemo, useState } from "react";
import {
    FiPlus,
    FiMoreHorizontal,
    FiTrash2,
    FiChevronLeft,
    FiChevronRight,
    FiMessageSquare,
} from "react-icons/fi";

function getId(chat) {
    return chat?._id || chat?.id || chat?.chatId;
}

export default function AITutorSidebar({
    chats = [],
    activeChatId,
    onSelect,
    onNewChat,
    onDelete,
    collapsed = false,
    onToggle,
}) {
    const [menuChatId, setMenuChatId] = useState(null);

    const sortedChats = useMemo(() => {
        return [...chats].sort((a, b) => {
            return (
                new Date(b.updatedAt || b.createdAt || 0) -
                new Date(a.updatedAt || a.createdAt || 0)
            );
        });
    }, [chats]);

    if (collapsed) {
        return (
            <div className="flex h-full flex-col items-center gap-3 border-r border-white/[0.06] bg-[#111113] py-4">
                <button
                    onClick={onToggle}
                    title="Expand sidebar"
                    className="flex h-10 w-10 items-center justify-center rounded-xl text-zinc-400 transition hover:bg-zinc-800 hover:text-white"
                >
                    <FiChevronRight size={19} />
                </button>

                <button
                    onClick={onNewChat}
                    title="New chat"
                    className="flex h-10 w-10 items-center justify-center rounded-xl text-zinc-300 transition hover:bg-indigo-500/10 hover:text-indigo-400"
                >
                    <FiPlus size={21} />
                </button>

                <div className="my-1 h-px w-7 bg-white/[0.08]" />

                {sortedChats.slice(0, 15).map(chat => {
                    const chatId = getId(chat);
                    const active =
                        String(chatId) === String(activeChatId);

                    return (
                        <button
                            key={chatId}
                            title={chat.title || "Conversation"}
                            onClick={() => onSelect(chatId)}
                            className={`flex h-10 w-10 items-center cursor-pointer justify-center rounded-xl transition ${active
                                    ? "bg-indigo-500/15 text-indigo-400"
                                    : "text-zinc-500 hover:bg-zinc-800 hover:text-zinc-200"
                                }`}
                        >
                            <FiMessageSquare size={17} />
                        </button>
                    );
                })}
            </div>
        );
    }

    return (
        <div className="flex h-full pt-20 min-h-0 flex-col border-r border-white/[0.06] bg-[#111113]">

            <div className="shrink-0 px-3 pb-5">
                <button
                    onClick={onNewChat}
                    className="flex w-full cursor-pointer items-center gap-3 rounded-xl px-3 py-3 text-[14px] text-zinc-200 transition hover:bg-zinc-800/80 hover:text-white"
                >
                    <FiPlus size={19} className="text-zinc-400" />
                    <span className="text-zinc-400">New chat</span>
                </button>
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4 [scrollbar-color:#3f3f46_transparent] [scrollbar-width:thin]">

                <div className="mb-2 px-3 py-2">
                    <span className="text-[13px] font-semibold text-zinc-500">
                        Recents
                    </span>
                </div>

                {sortedChats.length > 0 ? (
                    <div className="space-y-1">
                        {sortedChats.map(chat => {
                            const chatId = getId(chat);

                            const active =
                                String(chatId) === String(activeChatId);

                            return (
                                <div
                                    key={chatId}
                                    className={`group relative flex items-center rounded-xl transition ${active
                                            ? "bg-zinc-800/90"
                                            : "hover:bg-zinc-800/50"
                                        }`}
                                >
                                    <button
                                        onClick={() => onSelect(chatId)}
                                        className={`min-w-0 flex-1 cursor-pointer truncate px-3 py-[11px] text-left text-[13px] ${active
                                                ? "text-zinc-100"
                                                : "text-zinc-400 group-hover:text-zinc-200"
                                            }`}
                                    >
                                        {chat.title || "New conversation"}
                                    </button>

                                    <button
                                        onClick={() =>
                                            setMenuChatId(
                                                menuChatId === chatId
                                                    ? null
                                                    : chatId
                                            )
                                        }
                                        title="More options"
                                        className={`mr-1 cursor-pointer flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-zinc-400 transition hover:bg-zinc-700 hover:text-white ${menuChatId === chatId
                                                ? "opacity-100"
                                                : "opacity-0 group-hover:opacity-100 focus:opacity-100"
                                            }`}
                                    >
                                        <FiMoreHorizontal size={17} />
                                    </button>

                                    {menuChatId === chatId && (
                                        <>
                                            <button
                                                className="fixed inset-0 z-20 cursor-default"
                                                onClick={() => setMenuChatId(null)}
                                                aria-label="Close menu"
                                            />

                                            <div className="absolute cursor-pointer right-1 top-10 z-30 w-36 rounded-xl border border-zinc-700 bg-[#202024] p-1.5 shadow-xl">
                                                <button
                                                    onClick={() => {
                                                        onDelete(chatId);
                                                        setMenuChatId(null);
                                                    }}
                                                    className="flex cursor-pointer w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-xs text-red-400 transition hover:bg-red-500/10"
                                                >
                                                    <FiTrash2 size={14} />
                                                    Delete chat
                                                </button>
                                            </div>
                                        </>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                ) : (
                    <div className="px-3 py-3">
                        <p className="text-[13px] text-zinc-600">
                            No conversations yet
                        </p>
                    </div>
                )}
            </div>
        </div>
    );
}
