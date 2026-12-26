"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";

import {
    FiYoutube,
    FiExternalLink,
    FiFileText,
} from "react-icons/fi";

import AITutorChart from "./AITutorChart";

const BACKEND_URL =
    process.env.NEXT_PUBLIC_BACKEND_URL ||
    process.env.NEXT_PUBLIC_API_URL?.replace(/\/api\/?$/, "") ||
    "http://localhost:5000";

const APPROACH_LABELS = {
    normal: "Explanation",
    mathematical: "Mathematical",
    observational: "Observation",
    graphical: "Graphical",
    brute: "Direct method",
};

function getAttachmentUrl(attachment) {
    if (attachment.url?.startsWith("http")) return attachment.url;

    if (attachment.url) {
        return `${BACKEND_URL}${attachment.url.startsWith("/") ? "" : "/"}${attachment.url}`;
    }

    return null;
}

function getYouTubeId(video) {
    if (video.videoId) return video.videoId;

    const url = video.url || video.link;

    if (!url) return null;

    try {
        const parsed = new URL(url);

        if (parsed.hostname.includes("youtu.be")) {
            return parsed.pathname.slice(1);
        }

        if (parsed.hostname.includes("youtube.com")) {
            return parsed.searchParams.get("v") ||
                parsed.pathname.split("/").filter(Boolean).pop();
        }
    } catch {
        return null;
    }

    return null;
}

function getYouTubeUrl(video) {
    const id = getYouTubeId(video);

    if (id) {
        return `https://www.youtube.com/watch?v=${id}`;
    }

    return video.url || video.link || null;
}

function UserAttachments({ attachments = [] }) {
    if (!attachments.length) return null;

    return (
        <div className="mt-3 flex flex-wrap gap-2">
            {attachments.map((attachment, index) => {
                const url = getAttachmentUrl(attachment);
                const isImage = attachment.mimeType?.startsWith("image/");

                if (!url) return null;

                if (isImage) {
                    return (
                        <a
                            key={attachment._id || index}
                            href={url}
                            target="_blank"
                            rel="noreferrer"
                            className="block overflow-hidden rounded-xl border border-white/10"
                        >
                            <img
                                src={url}
                                alt={attachment.name || "Attached image"}
                                className="max-h-64 max-w-full object-contain"
                            />
                        </a>
                    );
                }

                return (
                    <a
                        key={attachment._id || index}
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="flex max-w-[240px] items-center gap-2 rounded-xl border border-white/10 bg-black/20 px-3 py-2.5 transition hover:bg-white/5"
                    >
                        <FiFileText className="shrink-0 text-zinc-400" />

                        <span className="truncate text-xs text-zinc-200">
                            {attachment.name || "Document"}
                        </span>
                    </a>
                );
            })}
        </div>
    );
}

function YouTubeRecommendations({ videos = [] }) {
    if (!Array.isArray(videos) || !videos.length) return null;

    const validVideos = videos.filter(video =>
        video &&
        typeof video === "object" &&
        getYouTubeUrl(video)
    );

    if (!validVideos.length) return null;

    return (
        <div className="mt-8 border-t border-white/[0.07] pt-5">
            <div className="mb-4 flex items-center gap-2">
                <FiYoutube className="text-red-500" size={18} />

                <h3 className="text-sm font-semibold text-zinc-200">
                    Recommended videos
                </h3>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {validVideos.map((video, index) => {
                    const videoId = getYouTubeId(video);
                    const videoUrl = getYouTubeUrl(video);

                    const thumbnail =
                        video.thumbnail ||
                        video.thumbnailUrl ||
                        (videoId
                            ? `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`
                            : null);

                    return (
                        <a
                            key={videoId || videoUrl || index}
                            href={videoUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="group min-w-0 overflow-hidden rounded-xl border border-white/[0.08] bg-[#111113] transition hover:border-indigo-500/40"
                        >
                            <div className="relative aspect-video overflow-hidden bg-zinc-900">
                                {thumbnail ? (
                                    <img
                                        src={thumbnail}
                                        alt={video.title || "YouTube video"}
                                        loading="lazy"
                                        className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                                    />
                                ) : (
                                    <div className="flex h-full items-center justify-center">
                                        <FiYoutube
                                            size={35}
                                            className="text-red-500"
                                        />
                                    </div>
                                )}

                                <div className="absolute inset-0 flex items-center justify-center bg-black/0 transition group-hover:bg-black/20">
                                    <div className="flex h-11 w-11 items-center justify-center rounded-full bg-red-600 text-white opacity-90 shadow-lg transition group-hover:scale-110">
                                        <FiYoutube size={22} />
                                    </div>
                                </div>
                            </div>

                            <div className="p-3">
                                <h4 className="line-clamp-2 text-sm font-medium leading-5 text-zinc-200 group-hover:text-white">
                                    {video.title || "Watch video"}
                                </h4>

                                {(video.channelTitle || video.channel) && (
                                    <p className="mt-1.5 text-xs text-zinc-500">
                                        {video.channelTitle || video.channel}
                                    </p>
                                )}

                                {video.description && (
                                    <p className="mt-2 line-clamp-2 text-xs leading-5 text-zinc-500">
                                        {video.description}
                                    </p>
                                )}

                                <div className="mt-3 flex items-center gap-1.5 text-xs text-zinc-500 transition group-hover:text-indigo-400">
                                    Watch on YouTube
                                    <FiExternalLink size={12} />
                                </div>
                            </div>
                        </a>
                    );
                })}
            </div>
        </div>
    );
}

export default function AITutorMessage({ message }) {
    const blocks = Array.isArray(message.blocks) ? message.blocks : [];

    if (message.role === "user") {
        return (
            <div className="flex justify-end py-3">
                <div className="max-w-[85%] rounded-2xl rounded-br-md bg-zinc-800/90 px-4 py-3 text-sm leading-7 text-zinc-100 sm:max-w-[75%]">
                    {message.content && (
                        <div className="whitespace-pre-wrap break-words">
                            {message.content}
                        </div>
                    )}

                    <UserAttachments attachments={message.attachments} />
                </div>
            </div>
        );
    }

    return (
        <div className="min-w-0 py-5">
            <div className="min-w-0 space-y-5">
                {blocks.map((block, index) => (
                    <div key={index} className="min-w-0">
                        {block.approach && (
                            <div className="mb-2 text-[11px] text-zinc-500">
                                {APPROACH_LABELS[block.approach] || "Explanation"}
                            </div>
                        )}

                        {block.type === "text" && (
                            <div className="prose prose-invert prose-sm max-w-none break-words text-sm leading-7 text-zinc-300 prose-headings:text-zinc-100 prose-strong:text-zinc-200 prose-code:text-indigo-300 prose-pre:border prose-pre:border-zinc-800 prose-pre:bg-[#111113]">
                                <ReactMarkdown
                                    remarkPlugins={[remarkMath]}
                                    rehypePlugins={[rehypeKatex]}
                                >
                                    {block.content}
                                </ReactMarkdown>
                            </div>
                        )}

                        {block.type === "equation" && (
                            <div className="overflow-x-auto rounded-xl border border-zinc-800 bg-[#111113] p-4">
                                <MathEquation latex={block.latex} />

                                {block.explanation && (
                                    <p className="mt-3 text-sm leading-6 text-zinc-400">
                                        {block.explanation}
                                    </p>
                                )}
                            </div>
                        )}

                        {block.type === "chart" && (
                            <AITutorChart block={block} />
                        )}

                        {block.type === "html_model" && (
                            <div className="my-5 overflow-hidden rounded-xl border border-zinc-800 bg-[#111113]">
                                <div className="border-b border-zinc-800 px-4 py-3">
                                    <h3 className="text-sm font-medium text-zinc-200">
                                        {block.title}
                                    </h3>

                                    {block.description && (
                                        <p className="mt-1 text-xs text-zinc-500">
                                            {block.description}
                                        </p>
                                    )}
                                </div>

                                <iframe
                                    title={block.title || "Interactive model"}
                                    srcDoc={block.html}
                                    sandbox="allow-scripts"
                                    className="w-full border-0 bg-white"
                                    style={{ height: "360px" }}
                                    loading="lazy"
                                />
                            </div>
                        )}
                    </div>
                ))}
            </div>

            <YouTubeRecommendations
                videos={message.resources || message.videos || message.youtubeVideos || []}
            />
        </div>
    );
}

function MathEquation({ latex }) {
    const [html, setHtml] = React.useState("");

    React.useEffect(() => {
        let active = true;

        import("katex").then(katex => {
            if (!active) return;

            try {
                setHtml(
                    katex.default.renderToString(latex, {
                        displayMode: true,
                        throwOnError: false,
                        strict: "ignore",
                    })
                );
            } catch {
                setHtml("");
            }
        });

        return () => {
            active = false;
        };
    }, [latex]);

    return (
        <div
            className="overflow-x-auto text-center text-zinc-100"
            dangerouslySetInnerHTML={{ __html: html }}
        />
    );
}
