const express = require("express");
const http = require("http");
const https = require("https");
const mongoose = require("mongoose");
const crypto = require("crypto");

const Simulation = require("../models/Simulation");
const isAuthenticated = require("../middleware/auth");

const router = express.Router();

const LLM_SERVICE_URL = (
  process.env.LLM_SERVICE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const LLM_TIMEOUT_MS = Number(process.env.LLM_TIMEOUT_MS) || 900000;

function postJson(url, payload, timeoutMs) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const transport = parsed.protocol === "https:" ? https : http;
    const body = JSON.stringify(payload);

    const req = transport.request(
      parsed,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(body),
        },
        timeout: timeoutMs,
      },
      (res) => {
        const chunks = [];
        res.on("data", (chunk) => chunks.push(chunk));
        res.on("end", () => {
          const raw = Buffer.concat(chunks).toString("utf8");
          let data = null;
          try {
            data = JSON.parse(raw);
          } catch {
            data = null;
          }
          resolve({
            status: res.statusCode || 502,
            ok: res.statusCode >= 200 && res.statusCode < 300,
            data,
          });
        });
      }
    );

    req.on("timeout", () => {
      const err = new Error("Upstream request timed out");
      err.name = "TimeoutError";
      req.destroy(err);
    });

    req.on("error", reject);
    req.write(body);
    req.end();
  });
}

const ALLOWED_IMAGE_MIME_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/jpg",
  "image/webp",
  "image/gif",
]);

function generateSlug(name) {
  const base = name
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

  return `${base || "simulation"}-${crypto.randomBytes(4).toString("hex")}`;
}

function isValidId(id) {
  return mongoose.Types.ObjectId.isValid(id);
}

const CATEGORIES = [
  "physics",
  "chemistry",
  "biology",
  "mathematics",
  "other",
];

const SELECTABLE_MODEL_ALIASES = {
  "gemini-4-carbon": "gemini-4-carbon",
  "gemini-4-neon": "gemini-4-neon",
  "gemini-helium": "gemini-helium",
  "gemini-4-helium": "gemini-helium",
  "gemini-4-hydrogen": "gemini-4-hydrogen",
  "gemini-3.8-flash": "gemini-3.8-flash",
  "gemini-3.6-flash": "gemini-3.6-flash",
  "gemini-3-flash-preview": "gemini-3-flash-preview",
  "gemini-3-flash": "gemini-3-flash-preview",
  "gemini-3.5-flash-lite": "gemini-3.5-flash-lite",
};

const VALID_RENDER_MODES = new Set(["2d", "both", "3d"]);

function validateSelectableModel(rawModel) {
  if (rawModel === undefined || rawModel === null || String(rawModel).trim() === "") {
    return { error: "Please select an AI model before continuing." };
  }
  const normalizedKey = String(rawModel).trim().toLowerCase();
  const resolved = SELECTABLE_MODEL_ALIASES[normalizedKey] || null;
  if (!resolved) {
    return {
      error:
        "Invalid model selected. Choose Gemini 4 Carbon, Gemini 4 Neon, Gemini Helium, Gemini 4 Hydrogen, Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3 Flash, or Gemini 3.5 Flash-Lite.",
    };
  }
  return { model: resolved };
}

function ensureInitialVersion(simulation) {
  if (!Array.isArray(simulation.versions)) {
    simulation.versions = [];
  }
  if (simulation.versions.length === 0 && simulation.htmlContent) {
    simulation.versions.push({
      version: 1,
      htmlContent: simulation.htmlContent,
      instruction: "Initial version",
      renderMode: simulation.renderMode || "both",
      model: null,
      createdAt: simulation.createdAt || new Date(),
    });
    if (!simulation.currentVersion) {
      simulation.currentVersion = 1;
    }
  }
}

function nextVersionNumber(simulation) {
  if (!Array.isArray(simulation.versions) || simulation.versions.length === 0) {
    return 1;
  }
  return Math.max(...simulation.versions.map((v) => v.version || 0)) + 1;
}

function formatVersionMeta(simulation) {
  const list =
    Array.isArray(simulation.versions) && simulation.versions.length > 0
      ? simulation.versions
      : [
          {
            version: simulation.currentVersion || 1,
            instruction: "Initial version",
            renderMode: simulation.renderMode || "both",
            model: null,
            createdAt: simulation.createdAt || new Date(),
          },
        ];

  return [...list]
    .sort((a, b) => (b.version || 0) - (a.version || 0))
    .map((v) => ({
      version: v.version,
      instruction: v.instruction || "Initial version",
      renderMode: v.renderMode || "both",
      model: v.model || null,
      createdAt: v.createdAt,
    }));
}

function sanitizeSimulationResponse(simulation) {
  const obj = typeof simulation.toObject === "function" ? simulation.toObject() : { ...simulation };
  obj.currentVersion = obj.currentVersion || 1;
  obj.versions = formatVersionMeta(simulation);
  return obj;
}

function inferCategory(...texts) {
  const combined = texts.filter(Boolean).join(" ").toLowerCase();

  const rules = [
    [
      "physics",
      /\b(physics|pendulum|projectile|gravity|orbit|kepler|wave|optics|refraction|lens|circuit|resistor|capacitor|magnetic|electric|force|momentum|kinematics|spring|harmonic|doppler|fluid|bernoulli|oscillation|mechanics)\b/g,
    ],
    [
      "chemistry",
      /\b(chemistry|chemical|titration|acid|base|ph|molar|molecule|orbital|reaction|thermochemistry|electrochem|redox|buffer|enthalpy|ideal gas|stoichiometry)\b/g,
    ],
    [
      "biology",
      /\b(biology|cell|dna|rna|enzyme|gene|protein|neuron|ecosystem|predator|prey|population|mitosis|osmosis|photosynthesis|epidemic|sir model)\b/g,
    ],
    [
      "mathematics",
      /\b(math|mathematics|calculus|derivative|integral|matrix|eigen|fourier|taylor|geometry|trigonometry|sine|cosine|probability|statistics|fractal|vector field|differential equation)\b/g,
    ],
  ];

  let bestCategory = "other";
  let bestScore = 0;

  for (const [category, pattern] of rules) {
    const matches = combined.match(pattern);
    const score = matches ? matches.length : 0;
    if (score > bestScore) {
      bestScore = score;
      bestCategory = category;
    }
  }

  return bestCategory;
}

function normalizeImagePayload(image) {
  if (image === undefined || image === null) {
    return null;
  }

  if (typeof image !== "object") {
    const err = new Error("Invalid image payload");
    err.statusCode = 400;
    throw err;
  }

  const rawMime = String(image.mimeType || image.mime_type || "")
    .trim()
    .toLowerCase();
  const mimeType = rawMime === "image/jpg" ? "image/jpeg" : rawMime;

  if (!ALLOWED_IMAGE_MIME_TYPES.has(mimeType)) {
    const err = new Error("Unsupported image format. Use PNG, JPEG, WEBP, or GIF.");
    err.statusCode = 400;
    throw err;
  }

  let data = typeof image.data === "string" ? image.data.trim() : "";
  const commaIdx = data.indexOf(",");
  if (data.startsWith("data:") && commaIdx !== -1) {
    data = data.slice(commaIdx + 1).trim();
  }

  if (!data || data.length < 8) {
    const err = new Error("Uploaded image data is invalid or empty.");
    err.statusCode = 400;
    throw err;
  }

  return {
    mime_type: mimeType,
    data,
  };
}

router.post("/generate", isAuthenticated, async (req, res) => {
  try {
    const {
      prompt,
      topic,
      image,
      model,
      render_mode,
      renderMode,
      visibility,
      category,
      allowComments,
    } = req.body || {};

    const rawRenderMode =
      render_mode !== undefined ? render_mode : renderMode;
    const normalizedRenderMode =
      rawRenderMode === undefined || rawRenderMode === null || String(rawRenderMode).trim() === ""
        ? "both"
        : String(rawRenderMode).trim().toLowerCase();
    if (!VALID_RENDER_MODES.has(normalizedRenderMode)) {
      return res.status(400).json({
        message: "Invalid render_mode. Choose '2d', 'both', or '3d'.",
      });
    }

    const { model: selectedModel, error: modelError } = validateSelectableModel(model);
    if (modelError) {
      return res.status(400).json({ message: modelError });
    }

    const rawPrompt =
      typeof prompt === "string"
        ? prompt
        : typeof topic === "string"
          ? topic
          : "";
    const cleanedPrompt = rawPrompt.trim();

    if (cleanedPrompt.length > 300) {
      return res.status(400).json({
        message: "Prompt must be 300 characters or fewer",
      });
    }

    let normalizedImage = null;
    try {
      normalizedImage = normalizeImagePayload(image);
    } catch (validationError) {
      return res.status(validationError.statusCode || 400).json({
        message: validationError.message,
      });
    }

    if (!normalizedImage && cleanedPrompt.length < 2) {
      return res.status(400).json({
        message: "Please enter a prompt (at least 2 characters) or upload an image",
      });
    }

    if (
      visibility !== undefined &&
      !["public", "private"].includes(visibility)
    ) {
      return res.status(400).json({
        message: "Invalid visibility",
      });
    }

    if (category !== undefined && category !== "" && !CATEGORIES.includes(category)) {
      return res.status(400).json({
        message: "Invalid category",
      });
    }

    if (
      allowComments !== undefined &&
      typeof allowComments !== "boolean"
    ) {
      return res.status(400).json({
        message: "allowComments must be a boolean",
      });
    }

    const fastApiPayload = {
      topic: cleanedPrompt,
      model: selectedModel,
      render_mode: normalizedRenderMode,
    };

    if (normalizedImage) {
      fastApiPayload.image = normalizedImage;
    }

    req.setTimeout(LLM_TIMEOUT_MS + 5000);
    res.setTimeout(LLM_TIMEOUT_MS + 5000);

    let llmResponse;
    try {
      llmResponse = await postJson(
        `${LLM_SERVICE_URL}/generate`,
        fastApiPayload,
        LLM_TIMEOUT_MS
      );
    } catch (networkError) {
      if (
        networkError.name === "TimeoutError" ||
        networkError.name === "AbortError"
      ) {
        return res.status(504).json({
          message: "Simulation generation timed out. Please try again.",
        });
      }

      console.error("FastAPI connection error:", networkError);
      return res.status(503).json({
        message: "Simulation AI service is unavailable. Please try again shortly.",
      });
    }

    const llmData = llmResponse.data;

    if (!llmResponse.ok) {
      const upstreamMessage =
        llmData?.detail ||
        llmData?.error ||
        llmData?.message ||
        "Failed to generate simulation";

      const status =
        (llmResponse.status >= 400 && llmResponse.status < 500) ||
        llmResponse.status === 503 ||
        llmResponse.status === 504
          ? llmResponse.status
          : 502;

      return res.status(status).json({
        message: typeof upstreamMessage === "string"
          ? upstreamMessage
          : "Failed to generate simulation",
      });
    }

    if (
      !llmData ||
      typeof llmData.html !== "string" ||
      !llmData.html.trim()
    ) {
      return res.status(502).json({
        message: "Simulation service returned empty HTML content",
      });
    }

    const name =
      String(llmData.title || cleanedPrompt || "Generated Simulation")
        .trim()
        .slice(0, 120) || "Generated Simulation";

    const description =
      String(llmData.explanation || `Interactive simulation for ${name}`)
        .trim()
        .slice(0, 500) || `Interactive simulation for ${name}`;

    const selectedVisibility = visibility || "private";
    const selectedCategory =
      category && CATEGORIES.includes(category)
        ? category
        : inferCategory(cleanedPrompt, name, description);

    const tags = Array.isArray(llmData.libraries)
      ? [
          ...new Set(
            llmData.libraries
              .map((item) => String(item || "").trim().toLowerCase())
              .filter(Boolean)
          ),
        ].slice(0, 8)
      : [];

    const savedRenderMode =
      typeof llmData.render_mode === "string" &&
      VALID_RENDER_MODES.has(llmData.render_mode)
        ? llmData.render_mode
        : normalizedRenderMode;

    const simulation = await Simulation.create({
      name,
      description,
      htmlContent: llmData.html,
      currentVersion: 1,
      versions: [
        {
          version: 1,
          htmlContent: llmData.html,
          instruction: cleanedPrompt || "Initial generated version",
          renderMode: savedRenderMode,
          model: selectedModel,
          createdAt: new Date(),
        },
      ],
      userId: req.user.id,
      slug: generateSlug(name),
      visibility: selectedVisibility,
      category: selectedCategory,
      renderMode: savedRenderMode,
      tags,
      publishedAt: selectedVisibility === "public" ? new Date() : null,
      allowComments:
        allowComments !== undefined ? allowComments : true,
    });

    return res.status(201).json({
      message: "Simulation generated and saved successfully",
      simulation: sanitizeSimulationResponse(simulation),
    });
  } catch (error) {
    console.error("Generate simulation proxy error:", error);

    return res.status(500).json({
      message: "Failed to generate and save simulation",
    });
  }
});

router.post("/", isAuthenticated, async (req, res) => {
  try {
    const {
      name,
      description,
      htmlContent,
      visibility,
      category,
      tags,
      allowComments,
    } = req.body;

    if (
      typeof name !== "string" ||
      typeof description !== "string" ||
      typeof htmlContent !== "string" ||
      !name.trim() ||
      !description.trim() ||
      !htmlContent.trim()
    ) {
      return res.status(400).json({
        message: "Name, description and HTML content are required",
      });
    }

    if (name.trim().length > 120 || description.trim().length > 500) {
      return res.status(400).json({
        message: "Name or description is too long",
      });
    }

    if (
      visibility !== undefined &&
      !["public", "private"].includes(visibility)
    ) {
      return res.status(400).json({
        message: "Invalid visibility",
      });
    }

    if (category && !CATEGORIES.includes(category)) {
      return res.status(400).json({
        message: "Invalid category",
      });
    }

    if (tags !== undefined && !Array.isArray(tags)) {
      return res.status(400).json({
        message: "Tags must be an array",
      });
    }

    if (
      allowComments !== undefined &&
      typeof allowComments !== "boolean"
    ) {
      return res.status(400).json({
        message: "allowComments must be a boolean",
      });
    }

    const selectedVisibility = visibility || "private";

    const simulation = await Simulation.create({
      name: name.trim(),
      description: description.trim(),
      htmlContent,
      currentVersion: 1,
      versions: [
        {
          version: 1,
          htmlContent,
          instruction: "Initial version",
          renderMode: "both",
          model: null,
          createdAt: new Date(),
        },
      ],

      userId: req.user.id,

      slug: generateSlug(name),

      visibility: selectedVisibility,
      category: category || "other",
      tags: tags || [],

      publishedAt:
        selectedVisibility === "public" ? new Date() : null,

      allowComments:
        allowComments !== undefined ? allowComments : true,
    });

    return res.status(201).json({
      message: "Simulation saved successfully",
      simulation: sanitizeSimulationResponse(simulation),
    });

  } catch (error) {
    console.error("Save simulation error:", error);

    return res.status(500).json({
      message: "Failed to save simulation",
    });
  }
});

router.get("/my", isAuthenticated, async (req, res) => {
  try {
    const simulations = await Simulation.find({
      userId: req.user.id,
    })
      .select("-htmlContent -versions")
      .sort({ createdAt: -1 });

    return res.json({
      count: simulations.length,
      simulations,
    });

  } catch (error) {
    console.error("Get user simulations error:", error);

    return res.status(500).json({
      message: "Failed to retrieve your simulations",
    });
  }
});

router.get("/", async (req, res) => {
  try {
    const {
      category,
      search,
      page = 1,
      limit = 12,
      sort = "newest",
    } = req.query;

    const currentPage = Math.max(1, parseInt(page) || 1);
    const perPage = Math.min(50, Math.max(1, parseInt(limit) || 12));

    const filter = {
      visibility: "public",
      publishedAt: { $ne: null },
    };

    if (category) {
      if (!CATEGORIES.includes(category)) {
        return res.status(400).json({
          message: "Invalid category",
        });
      }

      filter.category = category;
    }

    if (search && typeof search === "string") {
      const safeSearch = search.trim().slice(0, 100).replace(
        /[.*+?^${}()|[\]\\]/g,
        "\\$&"
      );

      filter.$or = [
        { name: { $regex: safeSearch, $options: "i" } },
        { description: { $regex: safeSearch, $options: "i" } },
        { tags: { $regex: safeSearch, $options: "i" } },
      ];
    }

    let sortOption = { publishedAt: -1 };

    if (sort === "oldest") {
      sortOption = { publishedAt: 1 };
    }

    const [simulations, total] = await Promise.all([
      Simulation.find(filter)
        .select("-htmlContent -versions")
        .populate("userId", "name avatar")
        .sort(sortOption)
        .skip((currentPage - 1) * perPage)
        .limit(perPage),

      Simulation.countDocuments(filter),
    ]);

    return res.json({
      simulations,
      pagination: {
        total,
        page: currentPage,
        limit: perPage,
        totalPages: Math.ceil(total / perPage),
        hasMore: currentPage * perPage < total,
      },
    });

  } catch (error) {
    console.error("Get simulations error:", error);

    return res.status(500).json({
      message: "Failed to retrieve simulations",
    });
  }
});

router.get("/:slug", isAuthenticated, async (req, res) => {
  try {
    const { slug } = req.params;

    const simulation = await Simulation.findOne({ slug })
      .select("-versions.htmlContent")
      .populate("userId", "name avatar");

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found",
      });
    }

    if (
      simulation.visibility === "private" &&
      simulation.userId?._id.toString() !== req.user.id.toString()
    ) {
      return res.status(403).json({
        message: "You don't have permission to view this simulation",
      });
    }

    res.status(200).json({
      simulation: {
        ...sanitizeSimulationResponse(simulation),
        isOwner: simulation.userId?._id.toString() === req.user.id.toString(),
      },
    });
  } catch (error) {
    console.error("Get simulation error:", error);

    res.status(500).json({
      message: "Failed to fetch simulation",
    });
  }
});

router.put("/:id", isAuthenticated, async (req, res) => {
  try {
    const { id } = req.params;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    const simulation = await Simulation.findOne({
      _id: id,
      userId: req.user.id,
    });

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found",
      });
    }

    const {
      name,
      description,
      htmlContent,
      category,
      tags,
      allowComments,
    } = req.body;

    if (name !== undefined) {
      if (
        typeof name !== "string" ||
        !name.trim() ||
        name.trim().length > 120
      ) {
        return res.status(400).json({
          message: "Invalid simulation name",
        });
      }

      simulation.name = name.trim();
    }

    if (description !== undefined) {
      if (
        typeof description !== "string" ||
        description.trim().length > 500
      ) {
        return res.status(400).json({
          message: "Invalid description",
        });
      }

      simulation.description = description.trim();
    }

    if (htmlContent !== undefined) {
      if (
        typeof htmlContent !== "string" ||
        !htmlContent.trim()
      ) {
        return res.status(400).json({
          message: "Invalid HTML content",
        });
      }

      if (htmlContent !== simulation.htmlContent) {
        ensureInitialVersion(simulation);
        const newVersion = nextVersionNumber(simulation);
        simulation.versions.push({
          version: newVersion,
          htmlContent,
          instruction: "Manual HTML edit",
          renderMode: simulation.renderMode || "both",
          model: null,
          createdAt: new Date(),
        });
        simulation.currentVersion = newVersion;
      }

      simulation.htmlContent = htmlContent;
    }

    if (category !== undefined) {
      if (!CATEGORIES.includes(category)) {
        return res.status(400).json({
          message: "Invalid category",
        });
      }

      simulation.category = category;
    }

    if (tags !== undefined) {
      if (!Array.isArray(tags)) {
        return res.status(400).json({
          message: "Tags must be an array",
        });
      }

      simulation.tags = tags;
    }

    if (allowComments !== undefined) {
      if (typeof allowComments !== "boolean") {
        return res.status(400).json({
          message: "allowComments must be a boolean",
        });
      }

      simulation.allowComments = allowComments;
    }

    await simulation.save();

    return res.json({
      message: "Simulation updated successfully",
      simulation: sanitizeSimulationResponse(simulation),
    });

  } catch (error) {
    console.error("Update simulation error:", error);

    return res.status(500).json({
      message: "Failed to update simulation",
    });
  }
});

router.post("/:id/ai-edit", isAuthenticated, async (req, res) => {
  try {
    const { id } = req.params;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    const { instruction, model, render_mode } = req.body || {};

    if (
      typeof instruction !== "string" ||
      instruction.trim().length < 2 ||
      instruction.trim().length > 2000
    ) {
      return res.status(400).json({
        message: "Edit instruction must be between 2 and 2000 characters",
      });
    }

    const { model: selectedModel, error: modelError } = validateSelectableModel(model);
    if (modelError) {
      return res.status(400).json({ message: modelError });
    }

    let requestedRenderMode = null;
    if (render_mode !== undefined && render_mode !== null && String(render_mode).trim() !== "") {
      const normalizedMode = String(render_mode).trim().toLowerCase();
      if (!VALID_RENDER_MODES.has(normalizedMode)) {
        return res.status(400).json({
          message: "Invalid render_mode. Choose '2d', 'both', or '3d'.",
        });
      }
      requestedRenderMode = normalizedMode;
    }

    const simulation = await Simulation.findOne({
      _id: id,
      userId: req.user.id,
    });

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found or you do not have permission to edit it",
      });
    }

    const cleanedInstruction = instruction.trim();

    const fastApiPayload = {
      instruction: cleanedInstruction,
      current_html: simulation.htmlContent,
      title: simulation.name,
      explanation: simulation.description,
      equations: [],
      libraries: [],
      model: selectedModel,
    };
    if (requestedRenderMode) {
      fastApiPayload.render_mode = requestedRenderMode;
    }

    req.setTimeout(LLM_TIMEOUT_MS + 5000);
    res.setTimeout(LLM_TIMEOUT_MS + 5000);

    let llmResponse;
    try {
      llmResponse = await postJson(
        `${LLM_SERVICE_URL}/edit`,
        fastApiPayload,
        LLM_TIMEOUT_MS
      );
    } catch (networkError) {
      if (
        networkError.name === "TimeoutError" ||
        networkError.name === "AbortError"
      ) {
        return res.status(504).json({
          message: "Simulation edit timed out. Please try again.",
        });
      }

      console.error("FastAPI edit connection error:", networkError);
      return res.status(503).json({
        message: "Simulation AI service is unavailable. Please try again shortly.",
      });
    }

    const llmData = llmResponse.data;

    if (!llmResponse.ok) {
      const upstreamMessage =
        llmData?.detail ||
        llmData?.error ||
        llmData?.message ||
        "Failed to edit simulation";

      const status =
        (llmResponse.status >= 400 && llmResponse.status < 500) ||
        llmResponse.status === 503 ||
        llmResponse.status === 504
          ? llmResponse.status
          : 502;

      return res.status(status).json({
        message:
          typeof upstreamMessage === "string"
            ? upstreamMessage
            : "Failed to edit simulation",
      });
    }

    if (
      !llmData ||
      typeof llmData.html !== "string" ||
      !llmData.html.trim()
    ) {
      return res.status(502).json({
        message: "Simulation service returned empty HTML content",
      });
    }

    ensureInitialVersion(simulation);
    const newVersion = nextVersionNumber(simulation);
    const savedRenderMode =
      typeof llmData.render_mode === "string" &&
      VALID_RENDER_MODES.has(llmData.render_mode)
        ? llmData.render_mode
        : requestedRenderMode || simulation.renderMode || "both";

    simulation.versions.push({
      version: newVersion,
      htmlContent: llmData.html,
      instruction: cleanedInstruction,
      renderMode: savedRenderMode,
      model: selectedModel,
      createdAt: new Date(),
    });
    simulation.htmlContent = llmData.html;
    simulation.renderMode = savedRenderMode;
    simulation.currentVersion = newVersion;

    await simulation.save();

    return res.json({
      message: `Simulation updated to version ${newVersion}`,
      simulation: sanitizeSimulationResponse(simulation),
    });
  } catch (error) {
    console.error("AI edit simulation error:", error);

    return res.status(500).json({
      message: "Failed to edit simulation",
    });
  }
});

router.get("/:id/versions", isAuthenticated, async (req, res) => {
  try {
    const { id } = req.params;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    const simulation = await Simulation.findOne({
      _id: id,
      userId: req.user.id,
    }).select("currentVersion renderMode createdAt versions.version versions.instruction versions.renderMode versions.model versions.createdAt");

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found or you do not have permission to view its history",
      });
    }

    return res.json({
      currentVersion: simulation.currentVersion || 1,
      versions: formatVersionMeta(simulation),
    });
  } catch (error) {
    console.error("Get simulation versions error:", error);

    return res.status(500).json({
      message: "Failed to fetch version history",
    });
  }
});

router.post("/:id/versions/:version/restore", isAuthenticated, async (req, res) => {
  try {
    const { id, version } = req.params;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    const versionNumber = Number(version);
    if (!Number.isInteger(versionNumber) || versionNumber < 1) {
      return res.status(400).json({
        message: "Invalid version number",
      });
    }

    const simulation = await Simulation.findOne({
      _id: id,
      userId: req.user.id,
    });

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found or you do not have permission to restore it",
      });
    }

    ensureInitialVersion(simulation);

    const target = simulation.versions.find((v) => v.version === versionNumber);
    if (!target) {
      return res.status(404).json({
        message: `Version ${versionNumber} not found`,
      });
    }

    simulation.htmlContent = target.htmlContent;
    simulation.renderMode = target.renderMode || simulation.renderMode || "both";
    simulation.currentVersion = target.version;

    await simulation.save();

    return res.json({
      message: `Restored version ${target.version}`,
      simulation: sanitizeSimulationResponse(simulation),
    });
  } catch (error) {
    console.error("Restore simulation version error:", error);

    return res.status(500).json({
      message: "Failed to restore simulation version",
    });
  }
});

router.delete("/:id", isAuthenticated, async (req, res) => {
  try {
    const { id } = req.params;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    const simulation = await Simulation.findOneAndDelete({
      _id: id,
      userId: req.user.id,
    });

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found",
      });
    }

    return res.json({
      message: "Simulation deleted successfully",
    });

  } catch (error) {
    console.error("Delete simulation error:", error);

    return res.status(500).json({
      message: "Failed to delete simulation",
    });
  }
});

router.patch("/:id/visibility", isAuthenticated, async (req, res) => {
  try {
    const { id } = req.params;
    const { visibility } = req.body;

    if (!isValidId(id)) {
      return res.status(400).json({
        message: "Invalid simulation ID",
      });
    }

    if (!["public", "private"].includes(visibility)) {
      return res.status(400).json({
        message: "Visibility must be public or private",
      });
    }

    const simulation = await Simulation.findOne({
      _id: id,
      userId: req.user.id,
    });

    if (!simulation) {
      return res.status(404).json({
        message: "Simulation not found",
      });
    }

    simulation.visibility = visibility;

    simulation.publishedAt =
      visibility === "public" ? new Date() : null;

    await simulation.save();

    return res.json({
      message: `Simulation is now ${visibility}`,
      simulation: {
        id: simulation._id,
        visibility: simulation.visibility,
        publishedAt: simulation.publishedAt,
      },
    });

  } catch (error) {
    console.error("Change visibility error:", error);

    return res.status(500).json({
      message: "Failed to change visibility",
    });
  }
});

module.exports = router;
