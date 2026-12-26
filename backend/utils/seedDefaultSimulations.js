const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const Simulation = require("../models/Simulation");

const PRESENTABLE_DIR = path.resolve(
  __dirname,
  "..",
  "..",
  "Presentable Simulations"
);

const DEFAULT_METADATA = {
  "archimedes_principle_simulation.html": {
    name: "Archimedes' Principle Studio",
    slugBase: "archimedes-principle-studio",
    description:
      "Interactive buoyancy and hydrostatics lab exploring fluid density, submerged volume, apparent weight, and force balance in 3D and 2D.",
    category: "physics",
    renderMode: "both",
    tags: ["physics", "buoyancy", "hydrostatics", "fluids", "archimedes", "showcase"],
  },
  "atomic_fission_3d_simulation.html": {
    name: "Supercritical Fission Core Studio",
    slugBase: "supercritical-fission-core-studio",
    description:
      "3D nuclear chain reaction and supercritical disassembly simulator visualizing neutron flux, multiplication factor, and energy release.",
    category: "physics",
    renderMode: "3d",
    tags: ["physics", "nuclear", "fission", "chain-reaction", "3d", "showcase"],
  },
  "cell_division_simulation.html": {
    name: "Cell Division Studio",
    slugBase: "cell-division-studio",
    description:
      "Interactive biology lab comparing mitosis, meiosis, and binary fission stages with live phase tracking and synced 3D/2D views.",
    category: "biology",
    renderMode: "both",
    tags: ["biology", "mitosis", "meiosis", "cell-division", "showcase"],
  },
  "double_pendulum_simulation.html": {
    name: "Double Pendulum Studio",
    slugBase: "double-pendulum-studio",
    description:
      "Chaotic Lagrangian mechanics simulator showing coupled oscillation, sensitivity to initial conditions, phase portraits, and energy conservation.",
    category: "physics",
    renderMode: "both",
    tags: ["physics", "chaos", "mechanics", "double-pendulum", "lagrangian", "showcase"],
  },
  "hodgkin_huxley_simulation.html": {
    name: "Hodgkin-Huxley Studio",
    slugBase: "hodgkin-huxley-studio",
    description:
      "Biophysical neuron axon action potential lab modeling membrane voltage, sodium and potassium ion currents, and gating variables.",
    category: "biology",
    renderMode: "both",
    tags: ["biology", "neuroscience", "hodgkin-huxley", "action-potential", "showcase"],
  },
  "lorentz_force_simulation-v2.html": {
    name: "Lorentz Force Studio",
    slugBase: "lorentz-force-studio",
    description:
      "Electromagnetism lab visualizing charged particle trajectories under crossed electric and magnetic fields, drift velocity, and cyclotron motion.",
    category: "physics",
    renderMode: "both",
    tags: ["physics", "electromagnetism", "lorentz-force", "fields", "showcase"],
  },
  "nuclear_reactor_3d_simulation.html": {
    name: "Nuclear Reactor Core Studio",
    slugBase: "nuclear-reactor-core-studio",
    description:
      "3D pressurized water reactor (PWR) kinetics and thermal-hydraulics simulator with control rods, coolant flow, and reactivity feedback.",
    category: "physics",
    renderMode: "3d",
    tags: ["physics", "nuclear", "reactor", "thermodynamics", "pwr", "showcase"],
  },
};

let cachedTemplates = null;

function toSlugBase(text) {
  return (
    String(text || "simulation")
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") || "simulation"
  );
}

function inferCategoryFromText(text) {
  const low = String(text || "").toLowerCase();
  if (/\b(cell|mitosis|meiosis|neuron|axon|hodgkin|biology|dna|rna|enzyme)\b/.test(low)) {
    return "biology";
  }
  if (/\b(chemistry|acid|base|titration|ph|molecule|reaction|orbital)\b/.test(low)) {
    return "chemistry";
  }
  if (/\b(math|calculus|matrix|fourier|geometry|probability|fractal)\b/.test(low)) {
    return "mathematics";
  }
  if (/\b(physics|pendulum|fission|reactor|lorentz|buoyancy|archimedes|force|gravity|wave|optics)\b/.test(low)) {
    return "physics";
  }
  return "other";
}

function inferRenderMode(html) {
  const low = html.toLowerCase();
  const has3d = low.includes("webglrenderer") || low.includes("view-3d") || low.includes("three@");
  const has2d =
    low.includes("view-2d") ||
    low.includes("mode-2d") ||
    low.includes("btn-2d") ||
    low.includes("2d view") ||
    low.includes("2d projection") ||
    low.includes("2d schematic") ||
    low.includes("2d cross-section");
  if (has3d && has2d) return "both";
  if (has3d) return "3d";
  return "2d";
}

function loadDefaultSimulationTemplates() {
  if (cachedTemplates) return cachedTemplates;

  if (!fs.existsSync(PRESENTABLE_DIR)) {
    console.warn(`[Seed] Presentable Simulations folder not found at ${PRESENTABLE_DIR}`);
    cachedTemplates = [];
    return cachedTemplates;
  }

  const files = fs
    .readdirSync(PRESENTABLE_DIR)
    .filter((file) => file.toLowerCase().endsWith(".html"))
    .sort();

  const templates = [];
  for (const file of files) {
    const htmlContent = fs.readFileSync(path.join(PRESENTABLE_DIR, file), "utf8");
    const known = DEFAULT_METADATA[file];
    if (known) {
      templates.push({
        ...known,
        htmlContent,
      });
      continue;
    }

    const titleMatch = htmlContent.match(/<title>([^<]+)<\/title>/i);
    const rawTitle = titleMatch
      ? titleMatch[1].split(/[—–-]/)[0].trim()
      : file.replace(/\.html$/i, "").replace(/[_-]+/g, " ");
    const name = rawTitle.slice(0, 120);
    templates.push({
      name,
      slugBase: toSlugBase(name),
      description: `Interactive showcase simulation: ${name}.`.slice(0, 500),
      category: inferCategoryFromText(`${file} ${name}`),
      renderMode: inferRenderMode(htmlContent),
      tags: ["showcase"],
      htmlContent,
    });
  }

  cachedTemplates = templates;
  return cachedTemplates;
}

function buildDefaultSimulationDocs(userId) {
  const templates = loadDefaultSimulationTemplates();
  return templates.map((tpl) => ({
    name: tpl.name,
    description: tpl.description,
    htmlContent: tpl.htmlContent,
    currentVersion: 1,
    versions: [
      {
        version: 1,
        htmlContent: tpl.htmlContent,
        instruction: "Initial showcase version",
        renderMode: tpl.renderMode,
        model: null,
        createdAt: new Date(),
      },
    ],
    userId,
    slug: `${tpl.slugBase}-${crypto.randomBytes(4).toString("hex")}`,
    visibility: "private",
    category: tpl.category,
    renderMode: tpl.renderMode,
    tags: tpl.tags,
    publishedAt: null,
    allowComments: true,
    likes: [],
  }));
}

async function seedDefaultSimulationsForUser(userId) {
  const docs = buildDefaultSimulationDocs(userId);
  if (docs.length === 0) return [];
  return Simulation.insertMany(docs, { ordered: false });
}

module.exports = {
  PRESENTABLE_DIR,
  loadDefaultSimulationTemplates,
  buildDefaultSimulationDocs,
  seedDefaultSimulationsForUser,
};

