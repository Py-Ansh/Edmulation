"use client"

import React, { useState } from 'react'

export default function SidebarChat() {
    const [messages, setMessages] = useState([
        { sender: 'bot', text: 'Hello! How can I assist you with the simulation?' },
        { sender: 'user', text: 'Can you explain the double slit experiment?' },
        { sender: 'bot', text: 'Certainly! The double slit experiment demonstrates that light and matter can display characteristics of both waves and particles. When particles such as electrons are fired at a barrier with two slits, they create an interference pattern on a screen behind the barrier, indicating wave-like behavior. However, when observed, they appear to go through one slit or the other, showing particle-like behavior.' },
    ]);

    return (
        <div className="bg-zinc-900 w-1/4 h-full m-2 p-2 rounded-md border-zinc-800 border-[1.5px]">

            <div className="flex flex-col h-full">
                <div className="flex-1 overflow-y-auto scrollbar-none">
                    <div className="flex flex-col space-y-2">
                        {messages.map((m, index) => {
                            return (<div key={index} className={`p-2 rounded-md ${m.sender === 'user' ? 'bg-violet-500 text-white self-end' : 'bg-zinc-800 text-zinc-300 self-start'}`}>
                                    {m.text}
                                </div>)
                        })}
                    </div>
                </div>
                <div className="mt-2">
                    <input
                        type="text"
                        placeholder="Type a message..."
                        className="w-full p-2 rounded-md bg-zinc-800 text-zinc-300 placeholder-zinc-500 focus:outline-none focus:ring-1 focus:ring-violet-500"
                    />
                </div>
            </div>
        </div>
    )
}
