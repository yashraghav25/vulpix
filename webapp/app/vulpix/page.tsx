'use client';

import { useState, useEffect } from 'react';
import { useAuth } from '@/auth/useAuth';
import { getProtectedData, getBackendHealth } from '@/services/protected';

export default function VulpixDashboard() {
  const { user } = useAuth();
  const [data, setData] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Check health on mount (Public endpoint)
  useEffect(() => {
    getBackendHealth()
      .then(setHealth)
      .catch((err) => console.error("Health check failed", err));
  }, []);

  const handleFetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getProtectedData();
      setData(result);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (!user) {
    return (
      <div className="flex h-screen items-center justify-center bg-neutral-50">
        <p className="text-neutral-500">Redirecting to login...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-white p-8">
      <div className="mx-auto max-w-4xl space-y-8">
        <header className="flex items-center justify-between border-b pb-6">
          <div>
            <h1 className="text-3xl font-bold font-heading text-neutral-900">Vulpix Dashboard</h1>
            <p className="text-neutral-500 font-body">Connected to Protected API</p>
          </div>
          <div className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${health ? 'bg-green-500' : 'bg-red-500'}`}></span>
            <span className="text-xs font-medium text-neutral-600 uppercase">
              {health ? 'Backend Online' : 'Backend Offline'}
            </span>
          </div>
        </header>

        <section className="space-y-4">
          <div className="rounded-2xl border border-neutral-200 p-6 bg-neutral-50">
            <h2 className="text-lg font-semibold text-neutral-800 mb-2">Authenticated User</h2>
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-full bg-violet-600 flex items-center justify-center text-white font-bold">
                {user.email?.[0].toUpperCase()}
              </div>
              <div>
                <p className="font-medium text-neutral-900">{user.email}</p>
                <p className="text-xs text-neutral-500">UID: {user.uid}</p>
              </div>
            </div>
          </div>

          <div className="flex gap-4">
            <button
              onClick={handleFetchData}
              disabled={loading}
              className="rounded-xl bg-violet-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-violet-700 disabled:opacity-50 transition-all"
            >
              {loading ? "Fetching..." : "Fetch Protected Data"}
            </button>
          </div>

          {error && (
            <div className="rounded-xl bg-red-50 p-4 border border-red-100 text-sm text-red-600">
              {error}
            </div>
          )}

          {data && (
            <div className="rounded-2xl border border-neutral-200 p-6 overscroll-contain">
              <h3 className="text-sm font-semibold text-neutral-500 uppercase mb-4 tracking-wider">
                Raw Protected Response
              </h3>
              <pre className="text-xs text-neutral-800 bg-neutral-50 p-4 rounded-xl overflow-auto max-h-60 border border-neutral-100">
                {JSON.stringify(data, null, 2)}
              </pre>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
