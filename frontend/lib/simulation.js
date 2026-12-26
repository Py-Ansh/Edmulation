import api from "@/lib/api";

const simulationAPI = {
    generate: async (data, accessToken) => {
        const res = await api.post("/simulations/generate", data, {
            timeout: 900000,
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    save: async (data, accessToken) => {
        const res = await api.post("/simulations", data, {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    getMySimulations: async (accessToken) => {
        const res = await api.get("/simulations/my", {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    getAll: async (params = {}) => {
        const res = await api.get("/simulations", { params });
        return res.data;
    },
    getBySlug: async (slug, accessToken) => {
        const res = await api.get(`/simulations/${slug}`, {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    update: async (id, data, accessToken) => {
        const res = await api.put(`/simulations/${id}`, data, {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    aiEdit: async (id, data, accessToken) => {
        const res = await api.post(`/simulations/${id}/ai-edit`, data, {
            timeout: 900000,
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    getVersions: async (id, accessToken) => {
        const res = await api.get(`/simulations/${id}/versions`, {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    restoreVersion: async (id, version, accessToken) => {
        const res = await api.post(
            `/simulations/${id}/versions/${version}/restore`,
            {},
            {
                headers: {
                    Authorization: `Bearer ${accessToken}`,
                },
            }
        );
        return res.data;
    },
    delete: async (id, accessToken) => {
        const res = await api.delete(`/simulations/${id}`, {
            headers: {
                Authorization: `Bearer ${accessToken}`,
            },
        });
        return res.data;
    },
    changeVisibility: async (id, visibility, accessToken) => {
        const res = await api.patch(
            `/simulations/${id}/visibility`,
            { visibility },
            {
                headers: {
                    Authorization: `Bearer ${accessToken}`,
                },
            }
        );
        return res.data;
    },
};

export default simulationAPI;