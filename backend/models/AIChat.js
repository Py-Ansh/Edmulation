const mongoose = require("mongoose");

const attachmentSchema = new mongoose.Schema(
    {
        name: {
            type: String,
            required: true,
        },
        mimeType: {
            type: String,
            required: true,
            enum: [
                "image/jpeg",
                "image/png",
                "image/webp",
                "application/pdf",
            ],
        },
        size: {
            type: Number,
            required: true,
        },
        filename: {
            type: String,
            required: true,
        },
        url: {
            type: String,
            required: true,
        },
    },
    { timestamps: false }
);

const resourceSchema = new mongoose.Schema(
    {
        videoId: {
            type: String,
            required: true,
        },
        title: {
            type: String,
            required: true,
        },
        channelTitle: {
            type: String,
            default: "",
        },
        description: {
            type: String,
            default: "",
        },
        thumbnail: {
            type: String,
            default: "",
        },
        publishedAt: {
            type: Date,
            default: null,
        },
        url: {
            type: String,
            required: true,
        },
    },
    { timestamps: false }
);

const messageSchema = new mongoose.Schema(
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
        attachments: {
            type: [attachmentSchema],
            default: [],
        },
        resources: {
            type: [resourceSchema],
            default: [],
        },
    },
    { timestamps: true }
);

const aiChatSchema = new mongoose.Schema(
    {
        userId: {
            type: mongoose.Schema.Types.ObjectId,
            ref: "User",
            required: true,
            index: true,
        },
        title: {
            type: String,
            default: "New conversation",
            trim: true,
            maxlength: 120,
        },
        messages: {
            type: [messageSchema],
            default: [],
        },
    },
    { timestamps: true }
);

aiChatSchema.index({ userId: 1, updatedAt: -1 });

module.exports = mongoose.model("AIChat", aiChatSchema);