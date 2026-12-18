const mongoose = require('mongoose');

const SimulationSchema = new mongoose.Schema({
    name: {
        type: String,
        required: true,
        trim: true,
        maxlength: 120,
    },
    description: {
        type: String,
        required: true,
        trim: true,
        maxlength: 500,
    },
    htmlContent: {
        type: String,
        required: true,
    },
    userId: {
        type: mongoose.Schema.Types.ObjectId,
        ref: 'User',
        required: true,
        index: true,
    },
    slug: {
        type: String,
        required: true,
        unique: true,
        trim: true,
        lowercase: true,
    },
    visibility: {
        type: String,
        enum: ['public', 'private'],
        default: 'private',
    },
    category: {
        type: String,
        enum: ['physics', 'chemistry', 'biology', 'mathematics', 'other'],
        default: 'other',
    },
    renderMode: {
        type: String,
        enum: ['2d', 'both', '3d'],
        default: 'both',
    },
    tags: {
        type: [{
            type: String,
            trim: true,
            lowercase: true,
        }],
        default: [],
    },
    publishedAt: {
        type: Date,
        default: null,
    },
    allowComments: {
        type: Boolean,
        default: true,
    },
    likes: [{
        type: mongoose.Schema.Types.ObjectId,
        ref: 'User',
    }],
}, { timestamps: true });

SimulationSchema.index({ visibility: 1, publishedAt: -1 });
SimulationSchema.index({ userId: 1, createdAt: -1 });

module.exports = mongoose.model('Simulation', SimulationSchema);