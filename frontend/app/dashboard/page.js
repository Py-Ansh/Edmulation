"use client";

import Link from 'next/link'

import { useAuth } from '@/context/AuthContext';
import React from 'react'

export default function Dashboard() {
    const { user, loading, logout } = useAuth();

    if (loading) {
        return (
            <div className='pt-24 px-4 lg:px-12'>
                <div className='h-5 w-40 animate-pulse rounded-md bg-zinc-700 mb-4'></div>
                <div className='h-5 w-20 animate-pulse rounded-md bg-zinc-700 mb-4'></div>
                <div className='h-5 w-60 animate-pulse rounded-md bg-zinc-700 mb-4'></div>
            </div>
        )
    }

    return (
        <div className='pt-24 px-4 lg:px-12'>
            <h1 className='text-4xl font-bold text-white'>Dashboard</h1>
            {user ? (<div>
                <div className='mt-2'>
                    <p className='text-zinc-400'>Welcome, {user.name}</p>
                </div>

                <div className='mt-8'>
                    <p className='text-2xl font-bold mb-4'>Simulations</p>
                    <div className='w-full flex flex-wrap gap-2'>
                        <div className='w-1/4 h-40 bg-zinc-800/[0.5] rounded-md p-2 border-zinc-700 border-[1.8px] hover:border-zinc-600 transition-all duration-200'>
                            <Link href="/simulation/young-double-slit-experiment">
                                <div className='w-full h-full p-2'>
                                    <p className='text-zinc-300'>Young Double Slit Experiment</p>
                                </div>
                            </Link>
                        </div>
                    </div>
                </div>
            </div>
            ) : (
                <div className='mt-4'>
                    <p className='text-white'>You are not logged in</p>
                </div>
            )}
        </div>
    )
}