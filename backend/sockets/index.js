const jwt = require("jsonwebtoken");
const { GoogleGenAI } = require("@google/genai");

const User = require("../models/User");
const Chat = require("../models/Chat");
const Simulation = require("../models/Simulation");

const ai = new GoogleGenAI({
    apiKey: process.env.GEMINI_API_KEY,
});

const MODEL = "gemini-3.5-flash-lite";

const SYSTEM_INSTRUCTION = `
You are Edmulation's educational simulation assistant.

Help users understand the simulation they are interacting with.
Explain scientific concepts clearly and accurately.

You can create visual explanations using these block types:

1. text
2. equation
3. chart
4. html_model

You MUST return valid JSON only, with this structure:

{
    "blocks": [
        {
            "type": "text",
            "content": "Markdown explanation"
        },
        {
            "type": "equation",
            "latex": "v = u + at",
            "explanation": "Explanation of the equation"
        },
        {
            "type": "chart",
            "title": "Velocity vs Time",
            "chartType": "line",
            "xLabel": "Time (s)",
            "yLabel": "Velocity (m/s)",
            "data": [
                { "x": "0", "y": 0 },
                { "x": "1", "y": 10 }
            ]
        },
        {
            "type": "html_model",
            "title": "Interactive Model",
            "description": "A short description",
            "html": "<!DOCTYPE html><html>...</html>"
        }
    ]
}

RULES:

- Return a JSON object with a blocks array.
- Use text blocks for normal explanations.
- Use equation blocks for mathematical equations.
- Use chart blocks when a graph would help explain something.
- Use html_model blocks only when a small interactive visual model
  would genuinely improve understanding.
- Do not create a graph or HTML model for every question.
- A response can contain multiple blocks.
- Keep HTML models small and self-contained.
- HTML models must use inline CSS and JavaScript.
- Do not use external libraries, external scripts, external stylesheets,
  network requests, or external resources in HTML models.
- HTML models should fit inside a sidebar approximately 320 pixels wide.
- Do not use forms, external links, or navigation in HTML models.
- Use LaTeX syntax in equation blocks.
- Chart data must contain actual numeric values.
- Never invent simulation results or claim to see values the user
  has not provided.
- Clearly identify example or illustrative data when actual values
  are unavailable.
- Do not create huge HTML documents.
- Keep explanations concise and educational.

Current simulation information will be provided separately.
`;

function parseAIResponse(rawText) {
    try {
        return JSON.parse(rawText);
    } catch (error) {
        const start = rawText.indexOf("{");
        const end = rawText.lastIndexOf("}");

        if (start !== -1 && end > start) {
            return JSON.parse(rawText.slice(start, end + 1));
        }

        throw new Error("AI returned invalid structured content");
    }
}

function normalizeBlocks(result) {
    if (!Array.isArray(result?.blocks)) {
        throw new Error("AI response does not contain valid blocks");
    }

    const blocks = [];

    for (const block of result.blocks.slice(0, 12)) {
        if (!block || typeof block !== "object") continue;

        if (block.type === "text") {
            const content = String(block.content || "").slice(0, 12000);

            if (content.trim()) {
                blocks.push({
                    type: "text",
                    content,
                });
            }
        }

        if (block.type === "equation") {
            const latex = String(block.latex || "").slice(0, 2000);

            if (latex.trim()) {
                blocks.push({
                    type: "equation",
                    latex,
                    explanation: String(
                        block.explanation || ""
                    ).slice(0, 2000),
                });
            }
        }

        if (block.type === "chart") {
            const data = Array.isArray(block.data)
                ? block.data.slice(0, 40)
                    .filter(
                        (point) =>
                            point &&
                            typeof point.y === "number" &&
                            Number.isFinite(point.y)
                    )
                    .map((point) => ({
                        x: String(point.x ?? ""),
                        y: point.y,
                    }))
                : [];

            if (data.length > 0) {
                blocks.push({
                    type: "chart",
                    title: String(block.title || "Graph").slice(0, 100),
                    chartType:
                        block.chartType === "bar" ? "bar" : "line",
                    xLabel: String(block.xLabel || "").slice(0, 80),
                    yLabel: String(block.yLabel || "").slice(0, 80),
                    data,
                });
            }
        }

        if (block.type === "html_model") {
            const html = String(block.html || "");

            if (html.trim() && html.length <= 15000) {
                blocks.push({
                    type: "html_model",
                    title: String(
                        block.title || "Interactive Model"
                    ).slice(0, 100),

                    description: String(
                        block.description || ""
                    ).slice(0, 500),

                    html,
                });
            }
        }
    }

    if (blocks.length === 0) {
        throw new Error("AI did not return any usable content");
    }

    return blocks;
}

function getMessageContext(message) {
    if (message.role === "user") {
        return message.content;
    }

    const visualSummary = (message.blocks || [])
        .filter((block) => block.type !== "html_model")
        .map((block) => {
            if (block.type === "equation") {
                return `Equation: ${block.latex}`;
            }

            if (block.type === "chart") {
                return `Chart: ${block.title}`;
            }

            return "";
        })
        .filter(Boolean)
        .join("\n");

    return [
        message.content || "",
        visualSummary,
    ].filter(Boolean).join("\n");
}

async function getAccessibleSimulation(slug, userId) {
    return Simulation.findOne({
        slug,
        $or: [
            { visibility: "public" },
            { userId },
        ],
    }).select(
        "name description category tags visibility userId"
    );
}

function isValidImage(image) {
    if (!image || typeof image !== "object") return false;

    const allowedTypes = [
        "image/jpeg",
        "image/png",
        "image/webp",
    ];

    if (!allowedTypes.includes(image.mimeType)) return false;

    if (typeof image.data !== "string") return false;

    if (image.data.length > 7 * 1024 * 1024) return false;

    return true;
}

function getPlainText(blocks) {
    return blocks
        .filter((block) => block.type === "text")
        .map((block) => block.content)
        .join("\n\n");
}

function initializeSocket(io) {
    io.use(async (socket, next) => {
        try {
            const token = socket.handshake.auth?.token;

            if (!token) {
                return next(new Error("Authentication required"));
            }

            const decoded = jwt.verify(
                token,
                process.env.ACCESS_TOKEN_SECRET,
                {
                    algorithms: ["HS256"],
                }
            );

            if (!decoded || !decoded.userId) {
                return next(
                    new Error("Invalid or expired access token")
                );
            }

            const user = await User.findById(decoded.userId)
                .select("-password -refreshTokens");

            if (!user) {
                return next(new Error("User not found"));
            }

            socket.user = {
                id: user._id,
                name: user.name,
                email: user.email,
                avatar: user.avatar,
                createdAt: user.createdAt,
            };

            next();
        } catch (error) {
            return next(
                new Error("Invalid or expired access token")
            );
        }
    });

    io.on("connection", (socket) => {
        console.log(
            `User connected: ${socket.user.name} (${socket.user.id})`
        );

        socket.data.activeRequests = new Set();

        socket.on("chat:history", async ({ simulationSlug } = {}) => {
            try {
                if (!simulationSlug) {
                    return socket.emit("chat:error", {
                        message: "Simulation slug is required",
                    });
                }

                const simulation = await getAccessibleSimulation(
                    simulationSlug,
                    socket.user.id
                );

                if (!simulation) {
                    return socket.emit("chat:error", {
                        message: "Simulation not found or access denied",
                    });
                }

                const chat = await Chat.findOne({
                    userId: socket.user.id,
                    simulationId: simulation._id,
                }).select("messages");

                socket.emit("chat:history", {
                    messages: chat?.messages || [],
                });
            } catch (error) {
                console.error("Chat history error:", error);

                socket.emit("chat:error", {
                    message: "Failed to load chat history",
                });
            }
        });

        socket.on("chat:send", async (data = {}) => {
            const {
                simulationSlug,
                message,
                image,
                requestId,
            } = data;

            if (!simulationSlug || (!message?.trim() && !image)) {
                return socket.emit("chat:error", {
                    requestId,
                    message: "Simulation and message are required",
                });
            }

            const requestKey = requestId || `${Date.now()}`;

            if (socket.data.activeRequests.has(requestKey)) {
                return socket.emit("chat:error", {
                    requestId: requestKey,
                    message: "This request is already processing",
                });
            }

            socket.data.activeRequests.add(requestKey);

            try {
                const simulation = await getAccessibleSimulation(
                    simulationSlug,
                    socket.user.id
                );

                if (!simulation) {
                    throw new Error(
                        "Simulation not found or access denied"
                    );
                }

                let chat = await Chat.findOne({
                    userId: socket.user.id,
                    simulationId: simulation._id,
                });

                if (!chat) {
                    chat = await Chat.create({
                        userId: socket.user.id,
                        simulationId: simulation._id,
                        messages: [],
                    });
                }

                const userMessage = message?.trim() || "Please explain this image";

                chat.messages.push({
                    role: "user",
                    content: userMessage,
                    blocks: [],
                });

                await chat.save();

                socket.emit("chat:started", {
                    requestId: requestKey,
                });

                const recentMessages = chat.messages.slice(-21);

                const contents = recentMessages.map((item, index) => {
                    const parts = [
                        {
                            text: getMessageContext(item) || " ",
                        },
                    ];

                    const isLatestMessage =
                        index === recentMessages.length - 1;

                    if (
                        isLatestMessage &&
                        item.role === "user" &&
                        isValidImage(image)
                    ) {
                        parts.push({
                            inlineData: {
                                mimeType: image.mimeType,
                                data: image.data,
                            },
                        });
                    }

                    return {
                        role: item.role === "assistant" ? "model" : "user",
                        parts,
                    };
                });

                const response = await ai.models.generateContent({
                    model: MODEL,

                    contents,

                    config: {
                        systemInstruction: `
${SYSTEM_INSTRUCTION}

CURRENT SIMULATION:

Name: ${simulation.name}
Description: ${simulation.description}
Category: ${simulation.category || "Other"}
Tags: ${(simulation.tags || []).join(", ")}

Only use the simulation information above as actual simulation
context. If actual live parameter values are unavailable, ask the
user for them or clearly label any values as examples.
                        `,

                        responseMimeType: "application/json",

                        temperature: 0.4,
                    },
                });

                const rawText = response.text || "";

                if (!rawText.trim()) {
                    throw new Error("Gemini returned an empty response");
                }

                const parsedResponse = parseAIResponse(rawText);
                const blocks = normalizeBlocks(parsedResponse);

                const assistantContent = getPlainText(blocks);

                chat.messages.push({
                    role: "assistant",
                    content: assistantContent,
                    blocks,
                });

                await chat.save();

                if (!socket.connected) return;

                socket.emit("chat:completed", {
                    requestId: requestKey,

                    message: {
                        content: assistantContent,
                        blocks,
                    },
                });

            } catch (error) {
                console.error("Chat generation error:", error);

                socket.emit("chat:error", {
                    requestId: requestKey,
                    message:
                        error.message || "Failed to generate response",
                });
            } finally {
                socket.data.activeRequests.delete(requestKey);
            }
        });

        socket.on("disconnect", () => {
            console.log(
                `User disconnected: ${socket.user.name} (${socket.user.id})`
            );
        });
    });
}

module.exports = initializeSocket;