'use client';

import React, { createContext, useContext, useEffect, useState } from 'react';
import { onAuthStateChanged, User, signOut, getIdToken } from 'firebase/auth';
import { auth } from '../firebase/firebaseClient';
import { useRouter, usePathname } from 'next/navigation';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  isValidating: boolean;
  logout: () => Promise<void>;
  getUserToken: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  isValidating: false,
  logout: async () => {},
  getUserToken: async () => null,
});

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true); // Initial Firebase load
  const [isValidating, setIsValidating] = useState(false); // Backend validation
  const [isAuthorized, setIsAuthorized] = useState<boolean | null>(null); // State: null (unknown), true, false
  
  const pathname = usePathname();
  const router = useRouter();
  
  const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || process.env.NEXT_PUBLIC_PROTECTED_API_URL || 'http://localhost:5000';

  // 1. Auth State Listener
  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
      setLoading(true);
      if (firebaseUser) {
        setIsValidating(true);
        try {
          const idToken = await getIdToken(firebaseUser);
          
          const response = await fetch(`${backendUrl}/api/auth/validate`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${idToken}`,
            },
            body: JSON.stringify({
              uid: firebaseUser.uid,
              email: firebaseUser.email,
            }),
          });

          if (response.ok) {
            setUser(firebaseUser);
            setIsAuthorized(true);
          } else {
            console.warn(`[Auth] Backend unauthorized: ${response.status}`);
            setIsAuthorized(false);
            setUser(null);
            await signOut(auth);
          }
        } catch (error) {
          console.error('[Auth] Validation failed:', error);
          setIsAuthorized(false);
          setUser(null);
          await signOut(auth);
        } finally {
          setIsValidating(false);
        }
      } else {
        setUser(null);
        setIsAuthorized(false);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, [backendUrl]);

  // 2. Internal Redirect Logic
  useEffect(() => {
    // Wait for all auth checks to complete before redirecting
    if (loading || isValidating) return;

    const isPublicPage = pathname === '/login' || pathname === '/signup';

    // Only redirect to login if we're CERTAIN the user is not authorized
    // isAuthorized must be explicitly false, not just null (which means "unknown")
    if (!user || isAuthorized === false) {
      if (!isPublicPage) {
        console.log("[Auth] Session not authorized. Redirecting to internal /login...");
        router.push('/login');
      }
    } else if (user && isAuthorized === true) {
      // Only redirect away from login/signup if we're CERTAIN the user is authorized
      if (isPublicPage) {
        console.log("[Auth] User authorized, redirecting from public page to home...");
        router.push('/');
      }
    }
    // If isAuthorized is null, we do nothing and let the loading states handle it
  }, [user, loading, isValidating, isAuthorized, pathname, router]);

  const logout = async () => {
    try {
      await signOut(auth);
      router.push('/login');
    } catch (error) {
      console.error('[Auth] Logout error:', error);
    }
  };

  const getUserToken = async () => {
    if (!auth.currentUser) return null;
    return await getIdToken(auth.currentUser);
  };

  const showLoader = loading || isValidating;

  return (
    <AuthContext.Provider value={{ user, loading: showLoader, isValidating, logout, getUserToken }}>
      {!showLoader && children}
      {showLoader && (
        <div className="flex h-screen w-screen items-center justify-center bg-[#111111]">
          <div className="flex flex-col items-center gap-6">
            <div className="relative">
              <div className="h-12 w-12 animate-spin rounded-full border-2 border-violet-500/20 border-t-violet-500"></div>
              <div className="absolute inset-0 h-12 w-12 animate-pulse rounded-full bg-violet-500/10 scale-150"></div>
            </div>
            <p className="text-sm font-semibold text-neutral-400 tracking-widest uppercase animate-pulse">
              {isValidating ? 'Verifying access' : 'Securing session'}
            </p>
          </div>
        </div>
      )}
    </AuthContext.Provider>
  );
};

export const useAuthContext = () => useContext(AuthContext);
