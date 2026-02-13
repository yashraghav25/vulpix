import { apiFetch } from "../lib/apiUtils";

/**
 * Service for interacting with the Protected API backend.
 */

// 1. GET /health (Public)
export async function getBackendHealth() {
  return apiFetch("/health");
}

// 2. GET /api/user-profile (Protected)
export async function getUserProfile() {
  return apiFetch("/api/user-profile");
}

// 3. GET /api/protected-data (Protected)
export async function getProtectedData() {
  return apiFetch("/api/protected-data");
}
