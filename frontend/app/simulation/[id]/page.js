import React from 'react'
import parse from 'html-react-parser';
import htmlContent from '@/sims/physics/young-double-slit-experiment.html';
import SidebarChat from '@/components/SidebarChat';

export default function Simulation() {
    return (
        <div className="pt-15 pb-4 relative w-full h-[calc(100vh-0rem)] overflow-hidden">
            <div className="w-full h-full flex">
                <div className="w-3/4 h-full relative scroll-auto overflow-y-auto scrollbar-none">
                    <iframe
                        srcDoc={htmlContent}
                        title="Young Double Slit Experiment Simulation"
                        className="w-full h-screen border-0"
                        sandbox="allow-scripts allow-same-origin"
                    />
                </div>
                <SidebarChat />
            </div>
        </div>
    )
}
