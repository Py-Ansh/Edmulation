const express = require("express");
const mongoose = require("mongoose");
const crypto = require("crypto");

const Simulation = require("../models/Simulation");
const isAuthenticated = require("../middleware/auth");

const router = express.Router();

function generateSlug(name) {
  const base = name
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

  return `${base}-${crypto.randomBytes(4).toString("hex")}`;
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
      simulation,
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
      .select("-htmlContent")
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
        .select("-htmlContent")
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
      simulation,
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
      simulation,
    });

  } catch (error) {
    console.error("Update simulation error:", error);

    return res.status(500).json({
      message: "Failed to update simulation",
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