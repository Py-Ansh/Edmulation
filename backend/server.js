require("dotenv").config();

const express = require("express");
const http = require("http");
const { Server } = require("socket.io");
const mongoose = require("mongoose");
const cookieParser = require("cookie-parser");
const cors = require("cors");

const authRoutes = require("./routes/auth");
const simulationRoutes = require("./routes/simulation");

const isAuthenticated = require("./middleware/auth");

const initializeSocket = require("./sockets");

const app = express();
const server = http.createServer(app);
server.requestTimeout = 15 * 60 * 1000;
server.headersTimeout = 65 * 1000;

const path = require("path");

const PORT = process.env.PORT || 5000;

app.use(
  cors({
    origin: process.env.FRONTEND_URL,
    credentials: true,
  })
);

app.use(express.json({ limit: "1mb" }));
app.use(cookieParser());

app.use("/api/auth", authRoutes);
app.use("/api/simulations", simulationRoutes);

app.use("/uploads", express.static(path.join(__dirname, "uploads")));

app.get("/api/dashboard", isAuthenticated, (req, res) => {
  res.json({
    message: "Welcome to Edmulation!",
    user: req.user,
  });
});

app.get("/health", (req, res) => {
  res.json({
    status: "Backend running",
  });
});

const io = new Server(server, {
  cors: {
    origin: process.env.FRONTEND_URL,
    methods: ["GET", "POST"],
    credentials: true,
  },
  maxHttpBufferSize: 8 * 1024 * 1024,
});

initializeSocket(io);

app.set("io", io);

async function startServer() {
  try {
    await mongoose.connect(process.env.MONGO_URI);

    console.log("MongoDB connected");

    server.listen(PORT, () => {
      console.log(`Server running on port ${PORT}`);
    });
  } catch (error) {
    console.error("Server startup error:", error);
    process.exit(1);
  }
}

startServer();