import SimulationClient from "./SimulationClient";

export const instant = false;

export default async function Page({ params }) {
    const { slug } = await params;

    return <SimulationClient slug={slug} />;
}