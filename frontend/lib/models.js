export const MODEL_OPTIONS = [
    { label: "Gemini 4 Carbon", shortLabel: "Carbon", value: "gemini-4-carbon" },
    { label: "Gemini 4 Neon", shortLabel: "Neon", value: "gemini-4-neon" },
    { label: "Gemini Helium", shortLabel: "Helium", value: "gemini-helium" },
    { label: "Gemini 4 Hydrogen", shortLabel: "Hydrogen", value: "gemini-4-hydrogen" },
    { label: "Gemini 3.8 Flash", shortLabel: "3.8 Flash", value: "gemini-3.8-flash" },
    { label: "Gemini 3.6 Flash", shortLabel: "3.6 Flash", value: "gemini-3.6-flash" },
    { label: "Gemini 3 Flash", shortLabel: "3 Flash", value: "gemini-3-flash-preview" },
    { label: "Gemini 3.5 Flash-Lite", shortLabel: "3.5 Lite", value: "gemini-3.5-flash-lite" },
];

export const DEFAULT_MODEL = "gemini-3.8-flash";

export const RENDER_MODE_OPTIONS = [
    { label: "2D Only", value: "2d", hint: "Fastest • Best for smaller models" },
    { label: "2D + 3D", value: "both", hint: "Synced 3D lab + 2D schematic" },
    { label: "3D Only", value: "3d", hint: "Interactive 3D apparatus" },
];

export function getModelLabel(value) {
    return MODEL_OPTIONS.find((item) => item.value === value)?.label || value || "";
}

