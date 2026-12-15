
"use client";

import { useMemo } from "react";
import Particles, { ParticlesProvider } from "@tsparticles/react";
import { loadSlim } from "@tsparticles/slim";

const initParticles = async (engine) => {
    await loadSlim(engine);
};

export default function ParticleBackground() {
    const options = useMemo(
        () => ({
            fullScreen: {
                enable: false,
            },

            fpsLimit: 60,
            detectRetina: true,

            particles: {
                number: {
                    value: 0,
                    density: {
                        enable: false,
                    },
                },
                color: {
                    value: ["#ffffff", "#8b7cff", "#4f8cff", "#ff647c"],
                },
                shape: {
                    type: "circle",
                },
                opacity: {
                    value: { min: 0.3, max: 0.9 },
                    animation: {
                        enable: true,
                        speed: 1,
                        minimumValue: 0.2,
                        sync: false,
                    },
                },
                size: {
                    value: { min: 1, max: 3 },
                },
                links: {
                    enable: true,
                    distance: 130,
                    color: "#8b7cff",
                    opacity: 0.35,
                    width: 1,
                },
                move: {
                    enable: true,
                    speed: 1.5,
                    random: true,
                    outModes: {
                        default: "destroy",
                    },
                },
            },

            interactivity: {
                detectsOn: "window",
                events: {
                    onHover: {
                        enable: true,
                        mode: "trail",
                    },
                    onClick: {
                        enable: false,
                    },
                },
                modes: {
                    trail: {
                        delay: 0.03,
                        pauseOnStop: true,
                        quantity: 4,
                        particles: {
                            color: {
                                value: ["#ffffff", "#8b7cff", "#4f8cff", "#ff647c"],
                            },
                            opacity: {
                                value: { min: 0.3, max: 0.8 },
                            },
                            size: {
                                value: { min: 1, max: 3 },
                            },
                            move: {
                                speed: 2,
                                outModes: {
                                    default: "destroy",
                                },
                            },
                        },
                    },
                },
            },

            interactivity: {
                detectsOn: "window",

                events: {
                    onHover: {
                        enable: true,
                        mode: "grab",
                    },

                    onClick: {
                        enable: true,
                        mode: "push",
                    },
                },

                modes: {
                    grab: {
                        distance: 180,
                        links: {
                            opacity: 0.8,
                        },
                    },

                    push: {
                        quantity: 4,
                    },
                },
            },
        }),
        []
    );

    return (
        <ParticlesProvider init={initParticles}>
            <Particles
                id="tsparticles"
                options={options}
                className="particles-canvas"
                particlesLoaded={(container) => {
                    console.log("Particles loaded successfully", container);
                }}
            />
        </ParticlesProvider>
    );
}
