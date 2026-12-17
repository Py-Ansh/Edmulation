const mongoose = require("mongoose");

const MessageSchema = new mongoose.Schema(
    {
        role: {
            type: String,
            enum: ["user", "assistant"],
            required: true,
        },
        content: {
            type: String,
            default: "",
        },
        blocks: {
            type: [mongoose.Schema.Types.Mixed],
            default: [],
        },

        createdAt: {
            type: Date,
            default: Date.now,
        },
    },
    { _id: true }
);

const ChatSchema = new mongoose.Schema(
    {
        userId: {
            type: mongoose.Schema.Types.ObjectId,
            ref: "User",
            required: true,
        },
        simulationId: {
            type: mongoose.Schema.Types.ObjectId,
            ref: "Simulation",
            required: true,
        },
        messages: {
            type: [MessageSchema],
            default: [],
        },
    },
    { timestamps: true }
);

ChatSchema.index(
    { userId: 1, simulationId: 1 },
    { unique: true }
);

module.exports = mongoose.model("Chat", ChatSchema);