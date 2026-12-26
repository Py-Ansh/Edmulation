const express = require("express");
const bcrypt = require("bcryptjs");
const jwt = require("jsonwebtoken");
const crypto = require("crypto");

const User = require("../models/User");
const isAuthenticated = require("../middleware/auth");
const {
  seedDefaultSimulationsForUser,
} = require("../utils/seedDefaultSimulations");

const router = express.Router();

const ACCESS_TOKEN_LIFETIME = "15m";
const REFRESH_TOKEN_DAYS = 7;

const REFRESH_COOKIE = "edmulation.refresh";
const IS_PRODUCTION = process.env.NODE_ENV === "production";

const REFRESH_COOKIE_OPTIONS = {
  httpOnly: true,
  secure: IS_PRODUCTION,
  sameSite: IS_PRODUCTION ? "none" : "lax",
  path: "/",
  maxAge: 7 * 24 * 60 * 60 * 1000,
};

function hashToken(token) {
  return crypto
    .createHash("sha256")
    .update(token)
    .digest("hex");
}

function createAccessToken(userId) {
  return jwt.sign(
    { userId: userId.toString() },
    process.env.ACCESS_TOKEN_SECRET,
    {
      expiresIn: ACCESS_TOKEN_LIFETIME,
      algorithm: "HS256",
    }
  );
}

function createRefreshToken(userId) {
  return jwt.sign(
    {
      userId: userId.toString(),
      jti: crypto.randomUUID(),
    },
    process.env.REFRESH_TOKEN_SECRET,
    {
      expiresIn: `${REFRESH_TOKEN_DAYS}d`,
      algorithm: "HS256",
    }
  );
}

function setRefreshCookie(res, token) {
  res.cookie(REFRESH_COOKIE, token, REFRESH_COOKIE_OPTIONS);
}

function clearRefreshCookie(res) {
  res.clearCookie(REFRESH_COOKIE, {
    httpOnly: true,
    secure: IS_PRODUCTION,
    sameSite: IS_PRODUCTION ? "none" : "lax",
    path: "/",
  });
}

function publicUser(user) {
  return {
    id: user._id,
    name: user.name,
    email: user.email,
    avatar: user.avatar,
    createdAt: user.createdAt,
  };
}

async function issueTokens(user, res) {
  const accessToken = createAccessToken(user._id);
  const refreshToken = createRefreshToken(user._id);

  user.refreshTokens.push({
    tokenHash: hashToken(refreshToken),
    expiresAt: new Date(
      Date.now() + REFRESH_TOKEN_DAYS * 24 * 60 * 60 * 1000
    ),
  });

  await user.save();

  setRefreshCookie(res, refreshToken);

  return {
    accessToken,
    user: publicUser(user),
  };
}

router.post("/register", async (req, res) => {
  try {
    const { name, email, password } = req.body;

    if (
      typeof name !== "string" ||
      typeof email !== "string" ||
      typeof password !== "string" ||
      !name.trim() ||
      !email.trim() ||
      !password
    ) {
      return res.status(400).json({
        message: "All fields are required",
      });
    }

    if (name.trim().length > 60) {
      return res.status(400).json({
        message: "Name is too long",
      });
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      return res.status(400).json({
        message: "Invalid email address",
      });
    }

    if (password.length < 8 || password.length > 72) {
      return res.status(400).json({
        message: "Password must be between 8 and 72 characters",
      });
    }

    const normalizedEmail = email.trim().toLowerCase();

    const existingUser = await User.findOne({
      email: normalizedEmail,
    });

    if (existingUser) {
      return res.status(409).json({
        message: "Email is already registered",
      });
    }

    const hashedPassword = await bcrypt.hash(password, 12);

    const user = await User.create({
      name: name.trim(),
      email: normalizedEmail,
      password: hashedPassword,
    });

    try {
      await seedDefaultSimulationsForUser(user._id);
    } catch (seedError) {
      console.error("Failed to seed default simulations for new user:", seedError);
    }

    const result = await issueTokens(user, res);

    return res.status(201).json({
      message: "Account created successfully",
      ...result,
    });
  } catch (error) {
    console.error("Register error:", error);

    if (error.code === 11000) {
      return res.status(409).json({
        message: "Email is already registered",
      });
    }

    return res.status(500).json({
      message: "Registration failed",
    });
  }
});

router.post("/login", async (req, res) => {
  try {
    const { email, password } = req.body;

    if (
      typeof email !== "string" ||
      typeof password !== "string" ||
      !email.trim() ||
      !password
    ) {
      return res.status(400).json({
        message: "Email and password are required",
      });
    }

    const user = await User.findOne({
      email: email.trim().toLowerCase(),
    }).select("+password");

    if (!user || !(await bcrypt.compare(password, user.password))) {
      return res.status(401).json({
        message: "Invalid email or password",
      });
    }

    const result = await issueTokens(user, res);

    return res.json({
      message: "Login successful",
      ...result,
    });
  } catch (error) {
    console.error("Login error:", error);

    return res.status(500).json({
      message: "Login failed",
    });
  }
});

router.post("/refresh", async (req, res) => {
  try {
    const token = req.cookies?.[REFRESH_COOKIE];

    if (!token) {
      clearRefreshCookie(res);

      return res.status(401).json({
        message: "Refresh token missing",
      });
    }

    const decoded = jwt.verify(
      token,
      process.env.REFRESH_TOKEN_SECRET,
      { algorithms: ["HS256"] }
    );

    const oldHash = hashToken(token);

    const user = await User.findOneAndUpdate(
      {
        _id: decoded.userId,
        refreshTokens: {
          $elemMatch: {
            tokenHash: oldHash,
            expiresAt: { $gt: new Date() },
          },
        },
      },
      {
        $pull: {
          refreshTokens: { tokenHash: oldHash },
        },
      },
      { returnDocument: "after" }
    );

    if (!user) {
      clearRefreshCookie(res);

      return res.status(401).json({
        message: "Refresh token is invalid or has been revoked",
      });
    }

    const result = await issueTokens(user, res);

    return res.json({
      message: "Token refreshed",
      accessToken: result.accessToken,
      user: result.user,
    });
  } catch (error) {
    console.error("Refresh error:", error.message);

    clearRefreshCookie(res);

    return res.status(401).json({
      message: "Refresh token expired or invalid",
    });
  }
});

router.get("/me", isAuthenticated, async (req, res) => {
  return res.json({
    user: publicUser(req.user),
  });
});

router.post("/logout", async (req, res) => {
  try {
    const token = req.cookies?.[REFRESH_COOKIE];

    if (token) {
      try {
        const decoded = jwt.verify(
          token,
          process.env.REFRESH_TOKEN_SECRET,
          { algorithms: ["HS256"] }
        );

        await User.updateOne(
          { _id: decoded.userId },
          {
            $pull: {
              refreshTokens: {
                tokenHash: hashToken(token),
              },
            },
          }
        );
      } catch (error) {}
    }

    clearRefreshCookie(res);

    return res.json({
      message: "Logged out successfully",
    });
  } catch (error) {
    console.error("Logout error:", error);

    return res.status(500).json({
      message: "Logout failed",
    });
  }
});

module.exports = router;
