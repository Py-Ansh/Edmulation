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
            <h1 className='text-3xl font-bold text-white'>Dashboard</h1>
            {user ? (
                <div className='mt-4'>
                    <p className='text-white'>Welcome, {user.name}</p>
                </div>
            ) : (
                <div className='mt-4'>
                    <p className='text-white'>You are not logged in</p>
                </div>
            )}
        </div>
    )
}