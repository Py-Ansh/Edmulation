"use client";

import { useEffect, useRef, useState } from "react";
import {
    FiArrowUp,
    FiPlus,
    FiX,
    FiFileText,
    FiCpu,
} from "react-icons/fi";

const MAX_FILE_SIZE = 8 * 1024 * 1024;
const MAX_FILES = 5;

const ALLOWED_TYPES = [
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
];

export default function AITutorInput({ onSend, loading = false }) {
    const [message, setMessage] = useState("");
    const [attachments, setAttachments] = useState([]);
    const [error, setError] = useState("");
    const [sending, setSending] = useState(false);

    const textareaRef = useRef(null);
    const fileInputRef = useRef(null);

    const isBusy = loading || sending;

    useEffect(() => {
        return () => {
            attachments.forEach(item => URL.revokeObjectURL(item.preview));
        };
    }, [attachments]);

    const handleFiles = event => {
        const selected = Array.from(event.target.files || []);
        event.target.value = "";
        setError("");

        if (attachments.length + selected.length > MAX_FILES) {
            setError(`You can attach up to ${MAX_FILES} files`);
            return;
        }

        const validFiles = [];

        for (const file of selected) {
            if (!ALLOWED_TYPES.includes(file.type)) {
                setError("Only JPG, PNG, WEBP and PDF files are supported");
                continue;
            }

            if (file.size === 0 || file.size > MAX_FILE_SIZE) {
                setError(`${file.name} must be smaller than 8 MB`);
                continue;
            }

            validFiles.push({
                id: crypto.randomUUID(),
                file,
                preview: URL.createObjectURL(file),
            });
        }

        setAttachments(previous => [...previous, ...validFiles]);
    };

    const removeAttachment = id => {
        setAttachments(previous => {
            const item = previous.find(file => file.id === id);

            if (item) URL.revokeObjectURL(item.preview);

            return previous.filter(file => file.id !== id);
        });
    };

    const readFile = file => new Promise((resolve, reject) => {
        const reader = new FileReader();

        reader.onload = () => {
            const data = String(reader.result || "").split(",")[1];

            if (!data) {
                reject(new Error(`Could not read ${file.name}`));
                return;
            }

            resolve({
                name: file.name,
                mimeType: file.type,
                size: file.size,
                data,
            });
        };

        reader.onerror = () => reject(
            new Error(`Could not read ${file.name}.`)
        );

        reader.readAsDataURL(file);
    });

    const sendMessage = async () => {
        const value = message.trim();

        if ((!value && !attachments.length) || isBusy) return;

        try {
            setError("");
            setSending(true);

            const files = await Promise.all(
                attachments.map(item => readFile(item.file))
            );

            await onSend(value, files);

            attachments.forEach(item => URL.revokeObjectURL(item.preview));

            setAttachments([]);
            setMessage("");

            if (textareaRef.current) {
                textareaRef.current.style.height = "auto";
            }
        } catch (err) {
            setError(err.message || "Unable to send message");
        } finally {
            setSending(false);
        }
    };

    const handleChange = event => {
        setMessage(event.target.value);

        const textarea = event.target;
        textarea.style.height = "auto";
        textarea.style.height = `${Math.min(textarea.scrollHeight, 140)}px`;
    };

    const handleKeyDown = event => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendMessage();
        }
    };

    useEffect(() => {
        const handleSuggestion = event => {
            if (typeof event.detail !== "string") return;

            setMessage(event.detail);

            requestAnimationFrame(() => {
                const textarea = textareaRef.current;
                if (!textarea) return;

                textarea.focus();
                textarea.style.height = "auto";
                textarea.style.height = `${Math.min(textarea.scrollHeight, 140)}px`;
            });
        };

        window.addEventListener("aitutor-suggestion", handleSuggestion);

        return () => {
            window.removeEventListener("aitutor-suggestion", handleSuggestion);
        };
    }, []);

    return (
        <div className="w-full">

            {attachments.length > 0 && (
                <div className="mb-3 flex flex-wrap gap-2">
                    {attachments.map(item => {
                        const isImage = item.file.type.startsWith("image/");

                        return (
                            <div
                                key={item.id}
                                className="group relative flex h-[58px] max-w-[190px] items-center gap-2 overflow-hidden rounded-xl border border-zinc-700 bg-[#18181b] pr-7"
                            >
                                {isImage ? (
                                    <img
                                        src={item.preview}
                                        alt={item.file.name}
                                        className="h-14 w-14 shrink-0 object-cover"
                                    />
                                ) : (
                                    <div className="flex h-14 w-14 shrink-0 items-center justify-center bg-zinc-800 text-zinc-400">
                                        <FiFileText size={22} />
                                    </div>
                                )}

                                <div className="min-w-0">
                                    <p className="truncate text-xs text-zinc-300">
                                        {item.file.name}
                                    </p>
                                    <p className="mt-1 text-[10px] text-zinc-500">
                                        {(item.file.size / 1024).toFixed(0)} KB
                                    </p>
                                </div>

                                <button
                                    type="button"
                                    onClick={() => removeAttachment(item.id)}
                                    disabled={isBusy}
                                    className="absolute right-1 top-1 flex h-5 w-5 items-center justify-center rounded-full bg-zinc-800 text-zinc-400 hover:text-white disabled:opacity-40"
                                >
                                    <FiX size={12} />
                                </button>
                            </div>
                        );
                    })}
                </div>
            )}

            <div className="flex min-h-[60px] items-center gap-3 rounded-full border border-zinc-700/80 bg-[#18181b] px-3 transition-colors focus-within:border-indigo-500/60">

                <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp,application/pdf"
                    multiple
                    onChange={handleFiles}
                    className="hidden"
                />

                <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={isBusy || attachments.length >= MAX_FILES}
                    title="Attach files"
                    className="flex cursor-pointer h-10 w-10 shrink-0 items-center justify-center rounded-full text-zinc-400 transition hover:bg-zinc-800 hover:text-zinc-100 disabled:opacity-40"
                >
                    <FiPlus size={24} strokeWidth={1.8} />
                </button>

                <textarea
                    ref={textareaRef}
                    value={message}
                    onChange={handleChange}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask anything..."
                    rows={1}
                    disabled={isBusy}
                    className="max-h-[140px] min-h-[28px] flex-1 resize-none bg-transparent py-3 text-[15px] leading-7 text-zinc-100 outline-none placeholder:text-zinc-500 disabled:opacity-50 scrollbar-none"
                />

                <div className="flex shrink-0 items-center gap-2">
                    

                    <button
                        type="button"
                        onClick={sendMessage}
                        disabled={(!message.trim() && !attachments.length) || isBusy}
                        title="Send message"
                        className="flex cursor-pointer h-11 w-11 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white transition hover:bg-indigo-500 disabled:bg-zinc-700 disabled:text-zinc-500"
                    >
                        <FiArrowUp size={21} strokeWidth={2.5} />
                    </button>
                </div>
            </div>

            {error && (
                <p className="mt-2 px-3 text-xs text-red-400">{error}</p>
            )}
        </div>
    );
}