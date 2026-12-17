const jwt = require("jsonwebtoken");
const User = require("../models/User");

function initializeSocket(io) {
    io.use(async (socket, next) => {
        try {
            const token = socket.handshake.auth?.token;

            if(!token) {
                return next(new Error("Authentication required"));
            }

            const decoded = jwt.verify(token, process.env.ACCESS_TOKEN_SECRET, {
                algorithms: ["HS256"],
            });

            if (!decoded || !decoded.userId) {
                return next(new Error("Invalid or expired access token"));
            }

            const user = await User.findById(decoded.userId).select("-password -refreshTokens");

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
            return next(new Error("Invalid or expired access token"));
        }
    });

    io.on("connection", (socket) => {
        console.log(`User connected: ${socket.user.name} (${socket.user.id})`);

        socket.on("disconnect", () => {
            console.log(`User disconnected: ${socket.user.name} (${socket.user.id})`);
        });
    });
}

module.exports = initializeSocket;