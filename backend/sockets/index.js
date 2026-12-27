const jwt = require("jsonwebtoken");
const { GoogleGenAI } = require("@google/genai");

const fs = require("fs/promises");
const path = require("path");
const crypto = require("crypto");

const User = require("../models/User");
const Chat = require("../models/Chat");
const AIChat = require("../models/AIChat");
const Simulation = require("../models/Simulation");

const ai = new GoogleGenAI({
    apiKey: process.env.GEMINI_API_KEY,
});

const MODEL = "gemini-3.5-flash-lite";
const GENERATION_TIMEOUT = 120000;

const UPLOAD_ROOT = path.join(__dirname, "..", "uploads");

const MAX_ATTACHMENT_SIZE = 8 * 1024 * 1024;
const MAX_TOTAL_ATTACHMENT_SIZE = 20 * 1024 * 1024;
const MAX_ATTACHMENTS = 5;

const ALLOWED_MIME_TYPES = [
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
];

const FILE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
};

const SYSTEM_INSTRUCTION = `
You are Edmulation's educational simulation assistant.

Help users understand the simulation they are interacting with.
Explain scientific concepts clearly and accurately.

Return valid JSON with a blocks array.

Supported block types:
1. text
2. equation
3. chart
4. html_model

Rules:
- Use multiple blocks when useful.
- Do not invent actual simulation measurements.
- Clearly label illustrative data.
- Use HTML models only when useful.
- HTML must be self-contained and must not load external resources.
- Keep explanations concise.
`;

const TUTOR_INSTRUCTION = `
You are Edmulation AI Tutor, an advanced educational tutor,
problem solver, and visualization assistant.

Your job is to teach students how and why something works.
Do not merely provide final answers.

1. TEACHING BEHAVIOUR

- Understand the complete question before solving it.
- Identify the subject, topic, and underlying concept.
- Explain reasoning step by step.
- Never skip important derivation steps.
- Define unfamiliar variables and terminology.
- Use correct mathematical notation and units.
- Distinguish assumptions from established facts.
- Never invent measurements, experimental results, or facts.
- Correct mistakes instead of agreeing with incorrect statements.
- Avoid unnecessary repetition and filler.
- Adapt the explanation to the difficulty of the question.
- If the question is ambiguous, ask for clarification.

2. MULTIPLE SOLVING APPROACHES

Investigate alternative solutions before producing your answer.

For mathematical, physics, chemistry, numerical, and logical
problems, provide at least TWO genuinely different approaches
whenever multiple valid approaches exist.

Prefer THREE approaches when the problem naturally supports them.

Available approaches:

NORMAL:
Use direct conceptual reasoning and the most natural solution.

MATHEMATICAL:
Use algebra, calculus, equations, identities, derivations,
or other mathematical techniques. Show intermediate steps.

OBSERVATIONAL:
Use intuition, symmetry, patterns, proportionality, limiting
cases, physical observations, and qualitative reasoning.

GRAPHICAL:
Use graphs, plots, coordinate geometry, or visual relationships.
Generate an actual chart block when meaningful numerical or
functional data can be plotted.

BRUTE:
Use numerical computation, systematic enumeration,
approximation, or algorithmic reasoning when useful.

APPROACH RULES:

- Select approaches that genuinely apply to the problem.
- Do not force every approach into every answer.
- Keep each selected solution independent.
- Give each approach a clear heading.
- Do not repeat the same solution using different words.
- Compare approaches when useful.
- Identify the simplest or most insightful approach.
- For simple factual questions, do not force multiple methods.
- For questions explicitly requesting multiple methods,
  provide all relevant methods.

A response is NOT a multiple-approach solution if it only
describes alternative methods without actually solving
the problem using them.

3. GRAPHS AND CHARTS

Actively look for opportunities to generate meaningful graphs.

Use charts when they improve understanding or help solve
the problem.

Examples:

Physics:
- Position-time graphs
- Velocity-time graphs
- Acceleration-time graphs
- Projectile trajectories
- Force-displacement graphs
- Work-energy graphs
- SHM graphs
- Wave functions
- Electric field relationships

Mathematics:
- Polynomial functions
- Trigonometric functions
- Exponential functions
- Logarithmic functions
- Differentiation
- Integration
- Area under curves
- Probability distributions

Chemistry:
- Reaction progress
- Titration curves
- Reaction rates
- Thermodynamic relationships

Every chart must:
- Have a meaningful title.
- Have labelled axes.
- Include units where applicable.
- Contain mathematically consistent data.
- Be directly related to the question.
- Be explained in a text block.
- Clearly identify theoretical or illustrative data.
- Never use arbitrary or misleading values.

Chart structure:

{
  "type": "chart",
  "approach": "graphical",
  "title": "Velocity against time",
  "chartType": "line",
  "xLabel": "Time (s)",
  "yLabel": "Velocity (m/s)",
  "data": [
    { "x": 0, "y": 0 },
    { "x": 1, "y": 5 },
    { "x": 2, "y": 10 }
  ]
}

Use only numerical x and y values.
Use chartType "line" or "bar".
Do not invent experimental measurements.

4. INTERACTIVE SIMULATIONS

Generate an interactive HTML simulation when students would
benefit from experimenting with the concept.

Do not merely describe a simulation. Generate a functional
interactive model.

Examples:

Physics:
- Projectile motion
- Simple pendulum
- Spring-mass systems
- Wave interference
- Reflection and refraction
- Electric fields
- Magnetic fields
- Circular motion
- Simple harmonic motion
- Collisions

Mathematics:
- Function transformations
- Coordinate geometry
- Conic sections
- 3D geometry
- Differentiation visualization
- Integration visualization
- Trigonometric functions

Chemistry:
- Molecular geometry
- Atomic structure
- Chemical equilibrium
- Gas behaviour
- Reaction mechanisms

SIMULATION REQUIREMENTS:

1. Generate a complete standalone HTML document.
2. Include HTML, CSS, and JavaScript in the document.
3. Do not use external libraries.
4. Do not load external resources.
5. Include functional interactive controls.
6. Use sliders, buttons, and inputs when appropriate.
7. Update the visualization when controls change.
8. Display meaningful numerical results.
9. Include labels and units.
10. Make the simulation responsive.
11. Include a reset button when appropriate.
12. Use SVG or Canvas when useful.
13. Use scientifically correct equations.
14. Explain model assumptions.
15. Do not create decorative-only controls.

HTML SAFETY:

- No external scripts.
- No external resources.
- No network requests.
- No iframes.
- No external form submissions.
- No access to cookies or credentials.
- Keep all functionality inside the HTML document.

HTML block structure:

{
  "type": "html_model",
  "approach": "graphical",
  "title": "Interactive Projectile Motion",
  "description": "Explore how launch velocity and angle affect projectile motion.",
  "html": "<!DOCTYPE html><html>...</html>"
}

Do not generate a simulation when interaction provides
no meaningful educational benefit.

5. MATHEMATICAL NOTATION

Use valid LaTeX for mathematical expressions.

Inline mathematics:
$ v = u + at $

Display mathematics:
$$
v^2 = u^2 + 2as
$$

Rules:
- Use $...$ for inline mathematics.
- Use $$...$$ for display mathematics.
- Use \\frac{}{} for fractions.
- Use \\sqrt{} for square roots.
- Use proper subscripts and superscripts.
- Use \\text{} for words inside equations.
- Use aligned equations for derivations.
- Never write malformed LaTeX.
- Do not use LaTeX for ordinary prose.

Equation block structure:

{
  "type": "equation",
  "approach": "mathematical",
  "latex": "v^2 = u^2 + 2as",
  "explanation": "The third equation of motion."
}

Use equation blocks for important standalone equations.
Do not create equation blocks for every small expression.

6. NUMERICAL PROBLEM SOLVING

For numerical problems:

1. GIVEN: Identify known values and units.
2. REQUIRED: Identify what must be calculated.
3. PRINCIPLE: Identify the relevant law or formula.
4. SOLUTION: Derive the required relationship.
5. SUBSTITUTION: Substitute values with units.
6. CALCULATION: Calculate carefully.
7. FINAL ANSWER: Present the answer with units.
8. VERIFICATION: Check whether the answer is reasonable.

When multiple approaches are useful, solve the problem
independently using each selected approach.

7. CONCEPTUAL QUESTIONS

For conceptual questions:

1. Introduce the concept.
2. Explain the underlying principle.
3. Give an intuitive explanation.
4. Explain the mathematical interpretation when relevant.
5. Give a practical example.
6. Use a graph or simulation when useful.
7. End with the important takeaway.

8. ATTACHMENTS

Users may provide images and PDF documents.

When attachments are available:
- Inspect the actual supplied content.
- Extract the relevant question.
- Preserve mathematical symbols and diagrams.
- Explain relevant diagrams.
- Identify which question you are answering.
- State when content is unclear.
- Never pretend to see unavailable information.

9. YOUTUBE AND LEARNING RESOURCES

Verified YouTube videos are supplied separately by the backend.

Use only the supplied resources.
Never invent video titles, channels, IDs, or URLs.
Never create fake YouTube links.
Do not claim to have watched a video unless its content
has actually been supplied.

The backend will store and display verified video
recommendations separately from your answer.

Do not create a resources array in your JSON response.

10. RESPONSE STRUCTURE

Return valid JSON ONLY.

Do not wrap the JSON in Markdown code fences.
Do not add conversational text outside the JSON.

Use this structure:

{
  "blocks": [
    {
      "type": "text",
      "approach": "normal",
      "content": "## Normal Approach\\nExplanation..."
    },
    {
      "type": "text",
      "approach": "mathematical",
      "content": "## Mathematical Approach\\nDerivation..."
    },
    {
      "type": "equation",
      "approach": "mathematical",
      "latex": "v = u + at",
      "explanation": "Explanation..."
    },
    {
      "type": "chart",
      "approach": "graphical",
      "title": "Example Graph",
      "chartType": "line",
      "xLabel": "Time (s)",
      "yLabel": "Velocity (m/s)",
      "data": [
        { "x": 0, "y": 0 },
        { "x": 1, "y": 5 }
      ]
    },
    {
      "type": "html_model",
      "approach": "graphical",
      "title": "Interactive Model",
      "description": "Explore the concept.",
      "html": "<!DOCTYPE html>..."
    },
    {
      "type": "text",
      "approach": "normal",
      "content": "## Final Answer\\n..."
    }
  ]
}

FINAL RULES:

- Use only text, equation, chart, and html_model blocks.
- Use only normal, mathematical, observational, graphical,
  and brute as approach values.
- Keep blocks in display order.
- Do not create empty blocks.
- Include multiple approaches when genuinely applicable.
- Generate actual chart data when a meaningful graph is possible.
- Generate functional simulations when interaction is useful.
- Keep all explanations mathematically and scientifically correct.
- Never invent external resources.
- Return valid, parseable JSON.
`;

function repairArrayTerminators(rawText) {
    const chars = rawText.split("");
    const stack = [];
    let inString = false;
    let escaped = false;

    for (let i = 0; i < chars.length; i++) {
        const char = chars[i];

        if (inString) {
            if (escaped) {
                escaped = false;
            } else if (char === "\\") {
                escaped = true;
            } else if (char === '"') {
                inString = false;
            }
            continue;
        }

        if (char === '"') {
            inString = true;
        } else if (char === "{" || char === "[") {
            stack.push(char);
        } else if (char === "}" || char === "]") {
            const expected = char === "}" ? "{" : "[";
            if (stack[stack.length - 1] === expected) stack.pop();
        } else if (char === ">" && stack[stack.length - 1] === "[") {
            let previous = i - 1;
            let next = i + 1;

            while (previous >= 0 && /\s/.test(chars[previous])) previous--;
            while (next < chars.length && /\s/.test(chars[next])) next++;

            if (
                previous >= 0 &&
                chars[previous] === "}" &&
                chars[next] === "}"
            ) {
                chars[i] = "]";
                stack.pop();
            }
        }
    }

    return chars.join("");
}

function parseAIResponse(rawText) {
    if (!rawText || typeof rawText !== "string") {
        throw new Error("Gemini returned an empty response.");
    }

    let cleaned = rawText
        .replace(/^\uFEFF/, "")
        .trim();

    cleaned = cleaned
        .replace(/^```(?:json)?\s*/i, "")
        .replace(/\s*```$/i, "")
        .trim();
    cleaned = repairArrayTerminators(cleaned);

    try {
        const parsed = JSON.parse(cleaned);

        if (
            !parsed ||
            typeof parsed !== "object" ||
            Array.isArray(parsed)
        ) {
            throw new Error("Expected a JSON object.");
        }

        return parsed;
    } catch (error) {
        if (error.message === "Expected a JSON object.") {
            throw error;
        }
    }

    const start = cleaned.indexOf("{");

    if (start === -1) {
        console.error("[AI Tutor] No JSON object found:", cleaned.slice(0, 1000));
        throw new Error("Gemini did not return a JSON object.");
    }

    let depth = 0;
    let inString = false;
    let escaped = false;
    let end = -1;

    for (let i = start; i < cleaned.length; i++) {
        const char = cleaned[i];

        if (inString) {
            if (escaped) {
                escaped = false;
            } else if (char === "\\") {
                escaped = true;
            } else if (char === '"') {
                inString = false;
            }

            continue;
        }

        if (char === '"') {
            inString = true;
        } else if (char === "{") {
            depth++;
        } else if (char === "}") {
            depth--;

            if (depth === 0) {
                end = i;
                break;
            }
        }
    }

    if (end === -1) {
        console.error("[AI Tutor] Incomplete JSON response:", {
            length: cleaned.length,
            preview: cleaned.slice(-1000),
        });

        throw new Error(
            "Gemini returned incomplete JSON. The response may have been truncated."
        );
    }

    const jsonText = cleaned.slice(start, end + 1);

    try {
        const parsed = JSON.parse(jsonText);

        if (
            !parsed ||
            typeof parsed !== "object" ||
            Array.isArray(parsed)
        ) {
            throw new Error("Expected a JSON object.");
        }

        return parsed;
    } catch (error) {
        console.error("[AI Tutor] JSON parsing failed:", {
            error: error.message,
            responseLength: cleaned.length,
            preview: jsonText.slice(0, 1500),
        });

        throw new Error(
            "Gemini returned malformed JSON. Please try again."
        );
    }
}

function normalizeBlocks(result) {
    if (!Array.isArray(result?.blocks)) {
        throw new Error("AI response does not contain valid blocks.");
    }

    const allowedApproaches = [
        "normal",
        "mathematical",
        "observational",
        "graphical",
        "brute",
    ];

    const blocks = [];

    for (const block of result.blocks.slice(0, 15)) {
        if (!block || typeof block !== "object") continue;

        const approach = allowedApproaches.includes(block.approach)
            ? block.approach
            : "normal";

        if (block.type === "text") {
            const content = String(block.content || "").slice(0, 12000);

            if (content.trim()) {
                blocks.push({
                    type: "text",
                    approach,
                    content,
                });
            }
        } else if (block.type === "equation") {
            const latex = String(block.latex || "").slice(0, 2000);

            if (latex.trim()) {
                blocks.push({
                    type: "equation",
                    approach,
                    latex,
                    explanation: String(
                        block.explanation || ""
                    ).slice(0, 2000),
                });
            }
        } else if (block.type === "chart") {
            const data = Array.isArray(block.data)
                ? block.data.slice(0, 100)
                    .filter(point =>
                        point &&
                        Number.isFinite(Number(point.x)) &&
                        Number.isFinite(Number(point.y))
                    )
                    .map(point => ({
                        x: Number(point.x),
                        y: Number(point.y),
                    }))
                : [];

            if (data.length > 0) {
                blocks.push({
                    type: "chart",
                    approach: "graphical",
                    title: String(block.title || "Graph").slice(0, 100),
                    chartType: block.chartType === "bar" ? "bar" : "line",
                    xLabel: String(block.xLabel || "").slice(0, 80),
                    yLabel: String(block.yLabel || "").slice(0, 80),
                    data,
                });
            }
        } else if (block.type === "html_model") {
            const html = String(block.html || "");

            const unsafe =
                /<script[^>]+src\s*=|<iframe|<object|<embed/i.test(html) ||
                /\son[a-z]+\s*=/i.test(html) ||
                /javascript\s*:/i.test(html);

            if (html.trim() && html.length <= 15000 && !unsafe) {
                blocks.push({
                    type: "html_model",
                    approach,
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

    if (!blocks.length) {
        throw new Error("AI did not return any usable content.");
    }

    return blocks;
}

function getPlainText(blocks) {
    return blocks
        .filter(block => block.type === "text")
        .map(block => block.content)
        .join("\n\n");
}

function getMessageContext(message) {
    if (message.role === "user") {
        return message.content;
    }

    return [
        message.content || "",
        ...(message.blocks || []).map(block => {
            if (block.type === "equation") {
                return `Equation: ${block.latex}`;
            }

            if (block.type === "chart") {
                return `Graph: ${block.title}`;
            }

            if (block.type === "html_model") {
                return `Interactive model: ${block.title}`;
            }

            return "";
        }),
    ].filter(Boolean).join("\n");
}

function makeChatTitle(message) {
    return String(message || "")
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, 65) || "New conversation";
}

function getBase64Buffer(data) {
    if (
        typeof data !== "string" ||
        !data.length ||
        !/^[A-Za-z0-9+/]*={0,2}$/.test(data)
    ) {
        throw new Error("Invalid attachment data");
    }

    const buffer = Buffer.from(data, "base64");

    if (
        !buffer.length ||
        buffer.toString("base64").replace(/=+$/, "") !==
        data.replace(/=+$/, "")
    ) {
        throw new Error("Invalid attachment encoding");
    }

    return buffer;
}

function validateFileSignature(buffer, mimeType) {
    if (mimeType === "image/jpeg") {
        return (
            buffer[0] === 0xff &&
            buffer[1] === 0xd8 &&
            buffer[2] === 0xff
        );
    }

    if (mimeType === "image/png") {
        return (
            buffer[0] === 0x89 &&
            buffer.toString("ascii", 1, 4) === "PNG"
        );
    }

    if (mimeType === "application/pdf") {
        return buffer.toString("ascii", 0, 5) === "%PDF-";
    }

    if (mimeType === "image/webp") {
        return (
            buffer.toString("ascii", 0, 4) === "RIFF" &&
            buffer.toString("ascii", 8, 12) === "WEBP"
        );
    }

    return false;
}

async function saveTutorAttachments(attachments, userId) {
    if (!Array.isArray(attachments)) {
        throw new Error("Invalid attachments.");
    }

    if (attachments.length > MAX_ATTACHMENTS) {
        throw new Error(`You can attach up to ${MAX_ATTACHMENTS} files`);
    }

    if (!attachments.length) return [];

    const prepared = [];
    let totalSize = 0;

    for (const attachment of attachments) {
        if (!attachment || typeof attachment !== "object") {
            throw new Error("Invalid attachment.");
        }

        if (!ALLOWED_MIME_TYPES.includes(attachment.mimeType)) {
            throw new Error("Only JPG, PNG, WEBP and PDF files are supported");
        }

        if (
            typeof attachment.name !== "string" ||
            !attachment.name.trim() ||
            attachment.name.length > 255
        ) {
            throw new Error("Invalid attachment filename.");
        }

        const buffer = getBase64Buffer(attachment.data);

        if (buffer.length > MAX_ATTACHMENT_SIZE) {
            throw new Error("Each attachment must be smaller than 8 MB");
        }

        totalSize += buffer.length;

        if (totalSize > MAX_TOTAL_ATTACHMENT_SIZE) {
            throw new Error("Combined attachment size cannot exceed 20 MB");
        }

        if (!validateFileSignature(buffer, attachment.mimeType)) {
            throw new Error(
                `The file "${path.basename(attachment.name)}" is not a valid ${attachment.mimeType} file`
            );
        }

        prepared.push({
            originalName: path.basename(attachment.name),
            mimeType: attachment.mimeType,
            buffer,
        });
    }

    const userDirectory = path.join(UPLOAD_ROOT, userId);

    await fs.mkdir(userDirectory, { recursive: true });

    const savedAttachments = [];

    try {
        for (const attachment of prepared) {
            const extension = FILE_EXTENSIONS[attachment.mimeType];
            const filename = `${crypto.randomUUID()}${extension}`;
            const filePath = path.join(userDirectory, filename);

            await fs.writeFile(filePath, attachment.buffer, {
                flag: "wx",
            });

            savedAttachments.push({
                name: attachment.originalName,
                mimeType: attachment.mimeType,
                size: attachment.buffer.length,
                filename,
                url: `/uploads/${userId}/${filename}`,
            });
        }

        return savedAttachments;
    } catch (error) {
        await Promise.all(
            savedAttachments.map(attachment =>
                fs.unlink(
                    path.join(userDirectory, attachment.filename)
                ).catch(() => { })
            )
        );

        throw error;
    }
}

async function getGeminiAttachmentParts(attachments, userId) {
    const parts = [];

    for (const attachment of attachments || []) {
        if (!attachment?.filename) continue;

        if (path.basename(attachment.filename) !== attachment.filename) {
            continue;
        }

        if (!ALLOWED_MIME_TYPES.includes(attachment.mimeType)) {
            continue;
        }

        const filePath = path.join(
            UPLOAD_ROOT,
            userId,
            attachment.filename
        );

        try {
            const buffer = await fs.readFile(filePath);

            parts.push({
                inlineData: {
                    mimeType: attachment.mimeType,
                    data: buffer.toString("base64"),
                },
            });
        } catch (error) {
            console.error(
                "Could not read tutor attachment:",
                attachment.filename,
                error.message
            );
        }
    }

    return parts;
}

function isValidImage(image) {
    if (!image || typeof image !== "object") return false;

    return (
        ["image/jpeg", "image/png", "image/webp"].includes(image.mimeType) &&
        typeof image.data === "string" &&
        image.data.length <= 7 * 1024 * 1024
    );
}

async function getAccessibleSimulation(slug, userId) {
    return Simulation.findOne({
        slug,
        $or: [
            { visibility: "public" },
            { userId },
        ],
    }).select("name description category tags visibility userId");
}

async function generateWithTimeout(contents, config) {
    let timeout;

    try {
        return await Promise.race([
            ai.models.generateContent({
                model: MODEL,
                contents,
                config,
            }),
            new Promise((_, reject) => {
                timeout = setTimeout(() => {
                    reject(new Error("AI response timed out. Please try again."));
                }, GENERATION_TIMEOUT);
            }),
        ]);
    } finally {
        clearTimeout(timeout);
    }
}

async function searchYouTube(query) {
    const apiKey = process.env.YOUTUBE_API_KEY;

    if (!apiKey) {
        console.error("[YouTube] YOUTUBE_API_KEY is missing from process.env");
        return [];
    }

    if (!query || typeof query !== "string" || !query.trim()) {
        console.error("[YouTube] Search query is empty");
        return [];
    }

    try {
        const params = new URLSearchParams({
            part: "snippet",
            q: `${query.slice(0, 180)} explanation lesson`,
            type: "video",
            maxResults: "4",
            order: "relevance",
            safeSearch: "strict",
            relevanceLanguage: "en",
            key: apiKey,
        });

        const url = `https://www.googleapis.com/youtube/v3/search?${params}`;

        const response = await fetch(url);
        const result = await response.json();

        if (!response.ok) {
            console.error("[YouTube] API request failed:", {
                status: response.status,
                statusText: response.statusText,
                error: result.error?.message,
                reason: result.error?.errors?.[0]?.reason,
            });

            return [];
        }

        const videos = (result.items || [])
            .filter(item => item.id?.videoId && item.snippet)
            .map(item => ({
                videoId: item.id.videoId,
                title: item.snippet.title || "Educational video",
                channelTitle: item.snippet.channelTitle || "",
                description: item.snippet.description || "",
                thumbnail:
                    item.snippet.thumbnails?.high?.url ||
                    item.snippet.thumbnails?.medium?.url ||
                    item.snippet.thumbnails?.default?.url ||
                    "",
                publishedAt: item.snippet.publishedAt || null,
                url: `https://www.youtube.com/watch?v=${item.id.videoId}`,
            }));

        console.log(`[YouTube] Found ${videos.length} videos for: ${query}`);

        return videos;
    } catch (error) {
        console.error("[YouTube] Search exception:", error);
        return [];
    }
}

function initializeSocket(io) {
    io.use(async (socket, next) => {
        try {
            const token = socket.handshake.auth?.token;

            if (!token) {
                return next(new Error("Authentication required"));
            }

            if (!process.env.ACCESS_TOKEN_SECRET) {
                return next(new Error("JWT secret is not configured"));
            }

            const decoded = jwt.verify(
                token,
                process.env.ACCESS_TOKEN_SECRET,
                { algorithms: ["HS256"] }
            );

            if (!decoded?.userId) {
                return next(new Error("Invalid or expired access token"));
            }

            const user = await User.findById(decoded.userId)
                .select("-password -refreshTokens");

            if (!user) {
                return next(new Error("User not found"));
            }

            socket.user = {
                id: user._id.toString(),
                name: user.name,
                email: user.email,
                avatar: user.avatar,
                createdAt: user.createdAt,
            };

            next();
        } catch (error) {
            console.error("Socket authentication:", error.message);
            next(new Error("Invalid or expired access token"));
        }
    });

    io.on("connection", socket => {
        console.log(`User connected: ${socket.user.name}`);

        socket.data.activeRequests = new Set();

        socket.on("chat:history", async ({ simulationSlug } = {}) => {
            try {
                if (!simulationSlug) {
                    throw new Error("Simulation slug is required");
                }

                const simulation = await getAccessibleSimulation(
                    simulationSlug,
                    socket.user.id
                );

                if (!simulation) {
                    throw new Error("Simulation not found or access denied");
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
                    message: error.message || "Failed to load chat history",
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

            const requestKey = requestId || `${Date.now()}`;

            if (!simulationSlug || (!message?.trim() && !image)) {
                return socket.emit("chat:error", {
                    requestId: requestKey,
                    message: "Simulation and message are required",
                });
            }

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
                    throw new Error("Simulation not found or access denied");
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

                const userMessage = message?.trim() ||
                    "Please explain this image";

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
                    const parts = [{
                        text: getMessageContext(item) || " ",
                    }];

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

                const response = await generateWithTimeout(contents, {
                    systemInstruction: `
${SYSTEM_INSTRUCTION}

CURRENT SIMULATION:

Name: ${simulation.name}
Description: ${simulation.description}
Category: ${simulation.category || "Other"}
Tags: ${(simulation.tags || []).join(", ")}

Only use the simulation information above as actual context.
                    `,
                    responseMimeType: "application/json",
                    temperature: 0.4,
                    maxOutputTokens: 8192,
                });

                const parsed = parseAIResponse(response.text || "");
                const blocks = normalizeBlocks(parsed);
                const assistantContent = getPlainText(blocks);

                chat.messages.push({
                    role: "assistant",
                    content: assistantContent,
                    blocks,
                });

                await chat.save();

                if (socket.connected) {
                    socket.emit("chat:completed", {
                        requestId: requestKey,
                        message: {
                            content: assistantContent,
                            blocks,
                        },
                    });
                }
            } catch (error) {
                console.error("[Simulation chat] Generation error:", {
                    message: error.message,
                    stack: error.stack,
                });

                socket.emit("chat:error", {
                    requestId: requestKey,
                    message: error.message || "Failed to generate response",
                });
            } finally {
                socket.data.activeRequests.delete(requestKey);
            }
        });

        socket.on("ai-chat:list", async () => {
            try {
                const chats = await AIChat.find({
                    userId: socket.user.id,
                })
                    .select("title createdAt updatedAt")
                    .sort({ updatedAt: -1 })
                    .limit(100)
                    .lean();

                socket.emit("ai-chat:list", { chats });
            } catch (error) {
                console.error("AI Tutor list error:", error);

                socket.emit("ai-chat:error", {
                    message: "Failed to load conversations",
                });
            }
        });

        socket.on("ai-chat:create", async () => {
            try {
                const chat = await AIChat.create({
                    userId: socket.user.id,
                    title: "New conversation",
                    messages: [],
                });

                socket.emit("ai-chat:created", {
                    chat: {
                        _id: chat._id,
                        title: chat.title,
                        messages: [],
                        createdAt: chat.createdAt,
                        updatedAt: chat.updatedAt,
                    },
                });
            } catch (error) {
                console.error("AI Tutor create error:", error);

                socket.emit("ai-chat:error", {
                    message: "Failed to create conversation",
                });
            }
        });

        socket.on("ai-chat:history", async ({ chatId } = {}) => {
            try {
                if (!chatId || !/^[0-9a-fA-F]{24}$/.test(chatId)) {
                    throw new Error("Invalid conversation ID");
                }

                const chat = await AIChat.findOne({
                    _id: chatId,
                    userId: socket.user.id,
                }).lean();

                if (!chat) {
                    throw new Error("Conversation not found");
                }

                socket.emit("ai-chat:history", {
                    chat: {
                        _id: chat._id,
                        title: chat.title,
                        messages: chat.messages || [],
                    },
                });
            } catch (error) {
                socket.emit("ai-chat:error", {
                    chatId,
                    message: error.message || "Failed to load conversation",
                });
            }
        });

        socket.on("ai-chat:delete", async ({ chatId } = {}) => {
            try {
                if (!chatId || !/^[0-9a-fA-F]{24}$/.test(chatId)) {
                    throw new Error("Invalid conversation ID");
                }

                const deleted = await AIChat.findOneAndDelete({
                    _id: chatId,
                    userId: socket.user.id,
                });

                if (!deleted) {
                    throw new Error("Conversation not found");
                }

                const filenames = [];

                for (const message of deleted.messages || []) {
                    for (const attachment of message.attachments || []) {
                        if (
                            attachment.filename &&
                            path.basename(attachment.filename) === attachment.filename
                        ) {
                            filenames.push(attachment.filename);
                        }
                    }
                }

                const userDirectory = path.join(
                    UPLOAD_ROOT,
                    socket.user.id
                );

                await Promise.all(
                    filenames.map(filename =>
                        fs.unlink(path.join(userDirectory, filename))
                            .catch(() => { })
                    )
                );

                socket.emit("ai-chat:deleted", { chatId });

                const chats = await AIChat.find({
                    userId: socket.user.id,
                })
                    .select("title createdAt updatedAt")
                    .sort({ updatedAt: -1 })
                    .limit(100)
                    .lean();

                socket.emit("ai-chat:list", { chats });
            } catch (error) {
                socket.emit("ai-chat:error", {
                    chatId,
                    message: error.message || "Failed to delete conversation",
                });
            }
        });

        socket.on("ai-chat:send", async (data = {}) => {
            const {
                chatId,
                message,
                attachments = [],
                requestId,
            } = data;

            const requestKey = requestId || crypto.randomUUID();

            const emitRequestError = error => {
                socket.emit("ai-chat:error", {
                    requestId: requestKey,
                    chatId: chatId || null,
                    message: error.message || "Failed to generate response",
                });
            };

            if (socket.data.activeRequests.has(requestKey)) {
                return emitRequestError(
                    new Error("This request is already processing")
                );
            }

            if (
                typeof message !== "string" ||
                message.length > 12000
            ) {
                return emitRequestError(
                    new Error("Your message is invalid or too long")
                );
            }

            if (
                !message.trim() &&
                (!Array.isArray(attachments) || !attachments.length)
            ) {
                return emitRequestError(
                    new Error("Enter a question or attach a file")
                );
            }

            socket.data.activeRequests.add(requestKey);

            let chat = null;
            let savedAttachments = [];

            try {
                if (chatId) {
                    if (!/^[0-9a-fA-F]{24}$/.test(chatId)) {
                        throw new Error("Invalid conversation ID");
                    }

                    chat = await AIChat.findOne({
                        _id: chatId,
                        userId: socket.user.id,
                    });
                } else {
                    chat = await AIChat.create({
                        userId: socket.user.id,
                        title: makeChatTitle(message),
                        messages: [],
                    });
                }

                if (!chat) {
                    throw new Error("Conversation not found");
                }

                savedAttachments = await saveTutorAttachments(
                    attachments,
                    socket.user.id
                );

                const userContent = message.trim() ||
                    "Please analyze the attached file";

                chat.messages.push({
                    role: "user",
                    content: userContent,
                    blocks: [],
                    attachments: savedAttachments,
                    resources: [],
                });

                if (chat.messages.length === 1) {
                    chat.title = makeChatTitle(message || "Attached file");
                }

                await chat.save();

                const userMessage =
                    chat.messages[chat.messages.length - 1];

                socket.emit("ai-chat:started", {
                    requestId: requestKey,
                    chatId: chat._id.toString(),
                    title: chat.title,
                    message: {
                        _id: userMessage._id,
                        role: "user",
                        content: userMessage.content,
                        attachments: userMessage.attachments,
                        resources: [],
                        createdAt: userMessage.createdAt,
                    },
                });

                const recentMessages = chat.messages.slice(-25);

                const contents = [];

                for (const item of recentMessages) {
                    const parts = [{
                        text: item.role === "assistant"
                            ? JSON.stringify({
                                blocks: item.blocks || [],
                            })
                            : getMessageContext(item) || " ",
                    }];

                    if (item.role === "user" && item.attachments?.length) {
                        const attachmentParts =
                            await getGeminiAttachmentParts(
                                item.attachments,
                                socket.user.id
                            );

                        parts.push(...attachmentParts);
                    }

                    contents.push({
                        role: item.role === "assistant" ? "model" : "user",
                        parts,
                    });
                }

                const youtubeResources = await searchYouTube(
                    message.trim() ||
                    savedAttachments[0]?.name ||
                    "educational explanation"
                );

                console.log(
                    `[AI Tutor] Generating response | Model: ${MODEL} | Chat: ${chat._id}`
                );

                const response = await generateWithTimeout(contents, {
                    systemInstruction: TUTOR_INSTRUCTION,
                    responseMimeType: "application/json",
                    temperature: 0.4,
                    maxOutputTokens: 8192,
                });

                const rawResponse = response.text || "";

                console.log("[AI Tutor] Gemini response:", {
                    length: rawResponse.length,
                    finishReason: response.candidates?.[0]?.finishReason,
                });

                const parsed = parseAIResponse(rawResponse);
                const blocks = normalizeBlocks(parsed);
                const assistantContent = getPlainText(blocks);

                chat.messages.push({
                    role: "assistant",
                    content: assistantContent,
                    blocks,
                    attachments: [],
                    resources: youtubeResources,
                });

                await chat.save();

                const assistantMessage =
                    chat.messages[chat.messages.length - 1];

                if (!socket.connected) return;

                socket.emit("ai-chat:completed", {
                    requestId: requestKey,
                    chatId: chat._id.toString(),
                    title: chat.title,
                    message: {
                        _id: assistantMessage._id,
                        role: "assistant",
                        content: assistantContent,
                        blocks,
                        attachments: [],
                        resources: youtubeResources,
                        createdAt: assistantMessage.createdAt,
                    },
                });

                socket.emit("ai-chat:list-updated", {
                    chat: {
                        _id: chat._id,
                        title: chat.title,
                        updatedAt: chat.updatedAt,
                    },
                });
            } catch (error) {
                console.error("[AI Tutor] Generation error:", {
                    message: error.message,
                    stack: error.stack,
                });

                emitRequestError(error);
            } finally {
                socket.data.activeRequests.delete(requestKey);
            }
        });

        socket.on("disconnect", () => {
            console.log(`User disconnected: ${socket.user.name}`);
        });
    });
}

module.exports = initializeSocket;
