'use client';

import { useAuthContext } from './AuthProvider';

/**
 * Custom hook for accessing auth state and methods.
 * Provides the current user, loading state, logout function, and token helper.
 */
export const useAuth = () => {
  const context = useAuthContext();
  
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  
  return context;
};
