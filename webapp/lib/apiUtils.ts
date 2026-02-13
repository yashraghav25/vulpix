import { auth } from "../firebase/firebaseClient";
import { getIdToken, signOut } from "firebase/auth";

/**
 * A reusable authenticated fetch helper for calling the Vulpix Protected API.
 * Automatically attaches the Firebase ID token to the Authorization header.
 */
export async function apiFetch(endpoint: string, options: RequestInit = {}) {
  const user = auth.currentUser;

  // Throw error if no user is found for protected routes
  // (Assuming public routes like /health don't use this or are handled separately)
  if (!user && !endpoint.includes('/health')) {
    throw new Error("Authentication required: No logged-in user found.");
  }

  let headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  // Attach token if user exists
  if (user) {
    const token = await getIdToken(user);
    headers["Authorization"] = `Bearer ${token}`;
  }

  const baseUrl = process.env.NEXT_PUBLIC_PROTECTED_API_URL || "http://localhost:5000";
  const url = `${baseUrl}${endpoint}`;

  const response = await fetch(url, {
    ...options,
    headers,
  });

  // Handle 401 Unauthorized
  if (response.status === 401) {
    console.warn("Unauthorized request. Redirecting to login...");
    await signOut(auth);
    const loginUrl = process.env.NEXT_PUBLIC_LOGIN_URL || "/";
    window.location.href = `${loginUrl}?error=session_expired`;
    throw new Error("Session expired. Please log in again.");
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    const error = new Error(errorData.message || `API Error: ${response.status}`);
    (error as any).status = response.status;
    (error as any).data = errorData;
    throw error;
  }

  return response.json();
}
