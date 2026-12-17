import EditSimulationClient from "./EditSimulationClient";

export const instant = false;

export default async function EditSimulationPage({ params }) {
    const { slug } = await params;

    return <EditSimulationClient slug={slug} />;
}