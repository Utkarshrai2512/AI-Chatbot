'use client';

import { useState } from 'react';
import { api } from '../lib/api';

export default function AuthForm({ mode }) {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const isRegister = mode === 'register';

  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true);
    try {
      const result = await api(`/auth/${isRegister ? 'register' : 'login'}`, {
        method: 'POST', body: JSON.stringify({ name, email, password })
      });
      localStorage.setItem('nova_token', result.token);
      window.location.href = '/';
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#090d18] px-4">
      <form onSubmit={submit} className="w-full max-w-md rounded-3xl border border-white/10 bg-[#111827] p-8 shadow-2xl">
        <div className="mb-7 text-center">
          <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-violet-600 text-2xl">✦</div>
          <h1 className="text-2xl font-bold">{isRegister ? 'Create your account' : 'Welcome back'}</h1>
          <p className="mt-2 text-sm text-slate-400">Continue to Nova AI Chatbot</p>
        </div>
        {isRegister && <label className="mb-4 block text-sm text-slate-300">Full name<input required value={name} onChange={e=>setName(e.target.value)} className="mt-2 w-full rounded-xl border border-white/10 bg-slate-900 p-3 outline-none focus:border-violet-500" /></label>}
        <label className="mb-4 block text-sm text-slate-300">Email<input type="email" required value={email} onChange={e=>setEmail(e.target.value)} className="mt-2 w-full rounded-xl border border-white/10 bg-slate-900 p-3 outline-none focus:border-violet-500" /></label>
        <label className="mb-5 block text-sm text-slate-300">Password<input type="password" required minLength={8} value={password} onChange={e=>setPassword(e.target.value)} className="mt-2 w-full rounded-xl border border-white/10 bg-slate-900 p-3 outline-none focus:border-violet-500" /><span className="mt-1 block text-xs text-slate-500">At least 8 characters</span></label>
        {error && <p className="mb-4 rounded-lg bg-red-500/10 p-3 text-sm text-red-300">{error}</p>}
        <button disabled={busy} className="w-full rounded-xl bg-violet-600 p-3 font-semibold hover:bg-violet-500 disabled:opacity-50">{busy ? 'Please wait…' : isRegister ? 'Create account' : 'Log in'}</button>
        <p className="mt-6 text-center text-sm text-slate-400">{isRegister ? 'Already registered?' : "Don't have an account?"} <a className="font-semibold text-violet-300 hover:underline" href={isRegister ? '/login' : '/register'}>{isRegister ? 'Log in' : 'Sign up'}</a></p>
      </form>
    </main>
  );
}
