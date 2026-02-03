import { auth } from "../../firebase/firebaseClient";
import { getIdToken } from "firebase/auth";

/**
 * Example function showing how to call a protected backend API.
 * It retrieves the Firebase ID token and attaches it as a Bearer token in the Authorization header.
 */
export async function fetchWithAuth(url: string, options: RequestInit = {}) {
  const user = auth.currentUser;
  
  if (!user) {
    throw new Error("No authenticated user found.");
  }

  // Get the ID token (refreshes if expired)
  const token = await getIdToken(user);

  const headers = {
    ...options.headers,
    "Content-Type": "application/json",
    "Authorization": `Bearer ${token}`,
  };

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.message || `API request failed with status ${response.status}`);
  }

  return await response.json();
}

/**
 * Usage Example:
 * 
 * const data = await fetchWithAuth("https://api.vulpix.com/v1/datasets");
 * console.log(data);
 */
