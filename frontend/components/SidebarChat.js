"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useSocket } from "@/context/SocketContext";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";

import {
    FaPaperPlane,
    FaPaperclip,
    FaTimes,
} from "react-icons/fa";

function createModelDocument(html) {
    const securityPolicy = `
        <meta
            http-equiv="Content-Security-Policy"
            content="
                default-src 'none';
                script-src 'unsafe-inline';
                style-src 'unsafe-inline';
                img-src data: blob:;
                font-src data:;
                connect-src 'none';
                frame-src 'none';
                object-src 'none';
                base-uri 'none';
                form-action 'none';
            "
        />
    `;

    if (/<head[^>]*>/i.test(html)) {
        return html.replace(
            /<head[^>]*>/i,
            (head) => head + securityPolicy
        );
    }

    if (/<html[^>]*>/i.test(html)) {
        return html.replace(
            /<html[^>]*>/i,
            (tag) => `${tag}<head>${securityPolicy}</head>`
        );
    }

    return `
        <!DOCTYPE html>
        <html>
            <head>
                <meta charset="UTF-8" />
                <meta
                    name="viewport"
                    content="width=device-width, initial-scale=1"
                />
                ${securityPolicy}
            </head>
            <body>
                ${html}
            </body>
        </html>
    `;
}

function MarkdownContent({ content }) {
    if (!content) return null;

    return (
        <div className="text-sm leading-6 break-words">
            <ReactMarkdown
                remarkPlugins={[remarkGfm, remarkMath]}
                rehypePlugins={[rehypeKatex]}
                components={{
                    p: ({ children }) => (
                        <p className="mb-2 last:mb-0">
                            {children}
                        </p>
                    ),

                    h1: ({ children }) => (
                        <h1 className="text-lg font-semibold text-white mt-3 mb-2">
                            {children}
                        </h1>
                    ),

                    h2: ({ children }) => (
                        <h2 className="text-base font-semibold text-white mt-3 mb-2">
                            {children}
                        </h2>
                    ),

                    h3: ({ children }) => (
                        <h3 className="text-sm font-semibold text-white mt-3 mb-2">
                            {children}
                        </h3>
                    ),

                    ul: ({ children }) => (
                        <ul className="list-disc pl-5 mb-2 space-y-1">
                            {children}
                        </ul>
                    ),

                    ol: ({ children }) => (
                        <ol className="list-decimal pl-5 mb-2 space-y-1">
                            {children}
                        </ol>
                    ),

                    li: ({ children }) => (
                        <li>{children}</li>
                    ),

                    strong: ({ children }) => (
                        <strong className="font-semibold text-white">
                            {children}
                        </strong>
                    ),

                    blockquote: ({ children }) => (
                        <blockquote className="border-l-2 border-violet-500 pl-3 my-2 text-zinc-400">
                            {children}
                        </blockquote>
                    ),

                    a: ({ children, href }) => (
                        <a
                            href={href}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-violet-400 underline"
                        >
                            {children}
                        </a>
                    ),

                    code: ({ children, className }) => (
                        <code className={`${className || ""} bg-black/30 text-violet-300 px-1 py-0.5 rounded text-xs`}>
                            {children}
                        </code>
                    ),

                    pre: ({ children }) => (
                        <pre className="bg-black/40 border border-zinc-700 rounded-lg p-3 my-2 overflow-x-auto text-xs">
                            {children}
                        </pre>
                    ),

                    table: ({ children }) => (
                        <div className="overflow-x-auto my-3">
                            <table className="w-full text-xs border-collapse">
                                {children}
                            </table>
                        </div>
                    ),

                    th: ({ children }) => (
                        <th className="border border-zinc-700 bg-black/30 p-2 text-left text-white">
                            {children}
                        </th>
                    ),

                    td: ({ children }) => (
                        <td className="border border-zinc-700 p-2">
                            {children}
                        </td>
                    ),

                    hr: () => (
                        <hr className="border-zinc-700 my-3" />
                    ),
                }}
            >
                {content}
            </ReactMarkdown>
        </div>
    );
}

function EquationBlock({ block }) {
    return (
        <div className="my-2 rounded-lg border border-zinc-700 bg-black/30 p-3 overflow-x-auto">
            <div className="text-xs text-violet-400 mb-2">
                Equation
            </div>

            <div className="text-white text-center text-base">
                <MarkdownContent
                    content={`$$\n${block.latex}\n$$`}
                />
            </div>

            {block.explanation && (
                <p className="text-xs text-zinc-400 mt-3">
                    {block.explanation}
                </p>
            )}
        </div>
    );
}

function ChartBlock({ block }) {
    const data = block.data || [];

    if (!data.length) return null;

    const width = 500;
    const height = 230;

    const left = 48;
    const right = 18;
    const top = 20;
    const bottom = 48;

    const graphWidth = width - left - right;
    const graphHeight = height - top - bottom;

    const values = data.map((point) => point.y);

    const minValue = Math.min(0, ...values);
    const maxValue = Math.max(1, ...values);

    const range = maxValue - minValue || 1;

    const getX = (index) => {
        if (data.length === 1) {
            return left + graphWidth / 2;
        }

        return left + (index / (data.length - 1)) * graphWidth;
    };

    const getY = (value) => {
        return top + ((maxValue - value) / range) * graphHeight;
    };

    const zeroY = getY(0);

    const points = data.map((point, index) => ({
        x: getX(index),
        y: getY(point.y),
    }));

    const linePoints = points
        .map((point) => `${point.x},${point.y}`)
        .join(" ");

    return (
        <div className="my-3 rounded-lg border border-zinc-700 bg-black/30 p-3 min-w-0">
            <h3 className="text-sm font-semibold text-white mb-1">
                {block.title}
            </h3>

            {block.yLabel && (
                <p className="text-[10px] text-zinc-500 mb-2">
                    {block.yLabel}
                </p>
            )}

            <div className="w-full overflow-hidden">
                <svg
                    viewBox={`0 0 ${width} ${height}`}
                    className="w-full h-auto"
                    role="img"
                    aria-label={block.title}
                >
                    {[0, 1, 2, 3, 4].map((index) => {
                        const y = top + (index / 4) * graphHeight;

                        const value =
                            maxValue - (index / 4) * range;

                        return (
                            <g key={index}>
                                <line
                                    x1={left}
                                    y1={y}
                                    x2={width - right}
                                    y2={y}
                                    stroke="#3f3f46"
                                    strokeDasharray="4 4"
                                />

                                <text
                                    x={left - 8}
                                    y={y + 3}
                                    textAnchor="end"
                                    fill="#a1a1aa"
                                    fontSize="10"
                                >
                                    {Number(value.toFixed(2))}
                                </text>
                            </g>
                        );
                    })}

                    <line
                        x1={left}
                        y1={top}
                        x2={left}
                        y2={height - bottom}
                        stroke="#71717a"
                    />

                    <line
                        x1={left}
                        y1={zeroY}
                        x2={width - right}
                        y2={zeroY}
                        stroke="#71717a"
                    />

                    {block.chartType === "line" && (
                        <>
                            <polyline
                                points={linePoints}
                                fill="none"
                                stroke="#a78bfa"
                                strokeWidth="3"
                                strokeLinejoin="round"
                                strokeLinecap="round"
                            />

                            {points.map((point, index) => (
                                <g key={index}>
                                    <circle
                                        cx={point.x}
                                        cy={point.y}
                                        r="4"
                                        fill="#c4b5fd"
                                        stroke="#7c3aed"
                                        strokeWidth="2"
                                    />
                                </g>
                            ))}
                        </>
                    )}

                    {block.chartType === "bar" &&
                        data.map((point, index) => {
                            const x = left +
                                (index / data.length) * graphWidth;

                            const barWidth =
                                graphWidth / data.length * 0.55;

                            const valueY = getY(point.y);

                            return (
                                <rect
                                    key={index}
                                    x={x + barWidth * 0.4}
                                    y={Math.min(valueY, zeroY)}
                                    width={barWidth}
                                    height={Math.max(
                                        1,
                                        Math.abs(zeroY - valueY)
                                    )}
                                    rx="3"
                                    fill="#8b5cf6"
                                />
                            );
                        })}

                    {/* X axis labels */}
                    {data.map((point, index) => {
                        const showLabel =
                            data.length <= 10 ||
                            index % Math.ceil(data.length / 8) === 0;

                        if (!showLabel) return null;

                        return (
                            <text
                                key={index}
                                x={getX(index)}
                                y={height - bottom + 18}
                                textAnchor="middle"
                                fill="#a1a1aa"
                                fontSize="10"
                            >
                                {String(point.x).slice(0, 8)}
                            </text>
                        );
                    })}

                    {block.xLabel && (
                        <text
                            x={left + graphWidth / 2}
                            y={height - 5}
                            textAnchor="middle"
                            fill="#a1a1aa"
                            fontSize="11"
                        >
                            {block.xLabel}
                        </text>
                    )}
                </svg>
            </div>
        </div>
    );
}

function HTMLModelBlock({ block }) {
    const document = createModelDocument(block.html || "");

    return (
        <div className="my-3 rounded-lg border border-zinc-700 bg-black/30 overflow-hidden">
            <div className="p-3 border-b border-zinc-700">
                <h3 className="text-sm font-semibold text-white">
                    {block.title}
                </h3>

                {block.description && (
                    <p className="text-xs text-zinc-400 mt-1">
                        {block.description}
                    </p>
                )}
            </div>

            <iframe
                title={block.title || "Interactive educational model"}
                srcDoc={document}
                sandbox="allow-scripts"
                referrerPolicy="no-referrer"
                className="w-full h-[320px] border-0 bg-white"
            />
        </div>
    );
}

function MessageContent({ message }) {
    const blocks = message.blocks || [];

    if (!blocks.length) {
        return <MarkdownContent content={message.text || ""} />;
    }

    return (
        <div className="flex flex-col gap-2 min-w-0">
            {blocks.map((block, index) => {
                switch (block.type) {
                    case "text":
                        return (
                            <MarkdownContent
                                key={index}
                                content={block.content}
                            />
                        );

                    case "equation":
                        return (
                            <EquationBlock
                                key={index}
                                block={block}
                            />
                        );

                    case "chart":
                        return (
                            <ChartBlock
                                key={index}
                                block={block}
                            />
                        );

                    case "html_model":
                        return (
                            <HTMLModelBlock
                                key={index}
                                block={block}
                            />
                        );

                    default:
                        return null;
                }
            })}
        </div>
    );
}

export default function SidebarChat({ slug, onClose }) {
    const { socket, connected } = useSocket();

    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState("");
    const [image, setImage] = useState(null);
    const [sending, setSending] = useState(false);
    const [error, setError] = useState("");

    const messagesEndRef = useRef(null);
    const fileInputRef = useRef(null);
    const pendingRequestRef = useRef(null);

    useEffect(() => {
        if (!socket || !connected || !slug) return;

        setMessages([]);
        setSending(false);
        pendingRequestRef.current = null;

        const handleHistory = (data) => {
            setMessages(
                (data.messages || []).map((message) => ({
                    ...message,

                    text:
                        message.text ||
                        message.content ||
                        "",

                    blocks: message.blocks || [],

                    sender:
                        message.sender ||
                        (message.role === "user" ? "user" : "bot"),

                    streaming: false,
                }))
            );
        };

        const handleStarted = (data) => {
            if (data.requestId !== pendingRequestRef.current) return;

            setSending(true);
        };

        const handleCompleted = (data) => {
            if (data.requestId !== pendingRequestRef.current) return;

            const response =
                typeof data.message === "string"
                    ? {
                        content: data.message,
                        blocks: [],
                    }
                    : data.message || {};

            setMessages((prev) => [
                ...prev,
                {
                    sender: "bot",
                    text: response.content || "",
                    blocks: response.blocks || [],
                    streaming: false,
                },
            ]);

            setSending(false);
            pendingRequestRef.current = null;
        };

        const handleError = (data) => {
            if (
                data.requestId &&
                data.requestId !== pendingRequestRef.current
            ) {
                return;
            }

            setError(data.message || "Something went wrong.");
            setSending(false);
            pendingRequestRef.current = null;
        };

        socket.on("chat:history", handleHistory);
        socket.on("chat:started", handleStarted);
        socket.on("chat:completed", handleCompleted);
        socket.on("chat:error", handleError);

        socket.emit("chat:history", {
            simulationSlug: slug,
        });

        return () => {
            socket.off("chat:history", handleHistory);
            socket.off("chat:started", handleStarted);
            socket.off("chat:completed", handleCompleted);
            socket.off("chat:error", handleError);
        };
    }, [socket, connected, slug]);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "end",
        });
    }, [messages]);

    function handleImageSelect(event) {
        const file = event.target.files?.[0];

        event.target.value = "";

        if (!file) return;

        if (!file.type.startsWith("image/")) {
            setError("Please select a valid image");
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            setError("Image size must be less than 5 MB");
            return;
        }

        setError("");

        const reader = new FileReader();

        reader.onload = () => {
            setImage({
                file,
                preview: reader.result,
            });
        };

        reader.onerror = () => {
            setError("Failed to read image");
        };

        reader.readAsDataURL(file);
    }

    function removeImage() {
        setImage(null);
    }

    const sendMessage = useCallback(() => {
        const message = input.trim();

        if (
            (!message && !image) ||
            !socket ||
            !connected ||
            sending
        ) {
            return;
        }

        const requestId = crypto.randomUUID();

        pendingRequestRef.current = requestId;

        const imageData = image
            ? {
                data: image.preview.split(",")[1],
                mimeType: image.file.type,
            }
            : null;

        setMessages((prev) => [
            ...prev,
            {
                sender: "user",
                text: message,
                image: image?.preview || null,
                blocks: [],
            },
        ]);

        setInput("");
        setImage(null);
        setSending(true);
        setError("");

        socket.emit("chat:send", {
            simulationSlug: slug,
            message,
            image: imageData,
            requestId,
        });
    }, [input, image, socket, connected, sending, slug]);

    function handleKeyDown(event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendMessage();
        }
    }

    return (
        <div className="bg-zinc-900 w-1/4 h-full m-2 p-3 rounded-md border border-zinc-800 flex flex-col min-w-0">

            <div className="flex items-center justify-between pb-3 border-b border-zinc-800 shrink-0">
                <h2 className="text-sm font-semibold text-white">
                    AI Assistant
                </h2>

                <div className="flex items-center gap-2">
                    <span
                        className={`w-2 h-2 rounded-full ${connected
                                ? "bg-green-500"
                                : "bg-red-500"
                            }`}
                    />

                    <span className="text-xs text-zinc-500">
                        {connected ? "Connected" : "Disconnected"}
                    </span>

                    {onClose && (
                        <button
                            type="button"
                            onClick={onClose}
                            className="ml-1 w-7 h-7 rounded-md text-zinc-400 hover:text-white hover:bg-zinc-800 flex items-center justify-center transition cursor-pointer"
                            aria-label="Collapse AI chat"
                            title="Collapse AI chat"
                        >
                            <FaTimes size={13} />
                        </button>
                    )}
                </div>
            </div>

            <div className="flex-1 overflow-y-auto scrollbar-none py-3 min-h-0">
                <div className="flex flex-col gap-3">

                    {messages.length === 0 && (
                        <div className="text-center mt-10">
                            <p className="text-sm text-zinc-300">
                                How can I help you?
                            </p>

                            <p className="text-xs text-zinc-500 mt-2">
                                Ask me anything about this simulation
                            </p>
                        </div>
                    )}

                    {messages.map((message, index) => (
                        <div
                            key={message._id || index}
                            className={`max-w-[95%] min-w-0 p-3 rounded-lg text-sm break-words ${message.sender === "user"
                                    ? "bg-violet-600 text-white self-end"
                                    : "bg-zinc-800 text-zinc-300 self-start w-full"
                                }`}
                        >
                            {message.image && (
                                <img
                                    src={message.image}
                                    alt="Uploaded image"
                                    className="max-w-full max-h-48 rounded-md mb-2 object-contain"
                                />
                            )}

                            {message.sender === "user" ? (
                                <p className="whitespace-pre-wrap">
                                    {message.text}
                                </p>
                            ) : (
                                <MessageContent message={message} />
                            )}
                        </div>
                    ))}

                    {sending && (
                        <div className="bg-zinc-800 text-zinc-400 self-start p-3 rounded-lg text-sm">
                            Thinking...
                        </div>
                    )}

                    <div ref={messagesEndRef} />
                </div>
            </div>

            {error && (
                <p className="text-xs text-red-400 mb-2 shrink-0">
                    {error}
                </p>
            )}

            {image && (
                <div className="relative w-fit mb-3 shrink-0">
                    <img
                        src={image.preview}
                        alt="Selected image"
                        className="w-20 h-20 object-cover rounded-lg border border-zinc-700"
                    />

                    <button
                        type="button"
                        onClick={removeImage}
                        className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-zinc-700 text-white flex items-center justify-center hover:bg-red-500 transition"
                        aria-label="Remove image"
                    >
                        <FaTimes size={11} />
                    </button>
                </div>
            )}

            <div className="flex items-center gap-2 pt-3 border-t border-zinc-800 shrink-0">

                <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handleImageSelect}
                    className="hidden"
                />

                <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={!connected || sending}
                    className="h-10 w-10 shrink-0 flex items-center justify-center rounded-lg bg-zinc-800 text-zinc-400 hover:text-white hover:bg-zinc-700 transition disabled:opacity-40"
                    aria-label="Attach image"
                >
                    <FaPaperclip size={15} />
                </button>

                <input
                    type="text"
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask something..."
                    disabled={!connected || sending}
                    className="flex-1 min-w-0 p-3 rounded-lg bg-zinc-800 text-sm text-white placeholder-zinc-500 outline-none focus:ring-1 focus:ring-violet-500 disabled:opacity-50"
                />

                <button
                    type="button"
                    onClick={sendMessage}
                    disabled={
                        !connected ||
                        sending ||
                        (!input.trim() && !image)
                    }
                    className="h-10 w-10 shrink-0 flex items-center justify-center rounded-lg bg-violet-600 text-white hover:bg-violet-500 transition disabled:opacity-40 disabled:cursor-not-allowed"
                    aria-label="Send message"
                >
                    <FaPaperPlane size={15} />
                </button>
            </div>
        </div>
    );
}
