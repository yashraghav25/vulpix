import { Response, NextFunction } from 'express';
import { adminAuth } from '../lib/firebaseAdmin';
import { AuthRequest } from '../types/auth';

/**
 * Middleware to verify Firebase ID tokens sent in the Authorization header.
 * Attaches the decoded user information to the request object.
 */
export const verifyToken = async (
  req: AuthRequest,
  res: Response,
  next: NextFunction
) => {
  const authHeader = req.headers.authorization;

  if (!authHeader || !authHeader.startsWith('Bearer ')) {
    console.warn(`[Auth] Missing or invalid Authorization header from ${req.ip}`);
    return res.status(401).json({
      error: 'Unauthorized',
      message: 'Missing or invalid Authorization header. Expected Format: Bearer <token>',
    });
  }

  const token = authHeader.split(' ')[1];

  try {
    const decodedToken = await adminAuth.verifyIdToken(token);
    
    // Attach user context to request
    req.user = {
      uid: decodedToken.uid,
      email: decodedToken.email,
    };

    next();
  } catch (error: any) {
    if (error.code === 'auth/id-token-expired') {
      console.warn(`[Auth] Token expired for user ID: ${error.uid || 'unknown'}`);
      return res.status(401).json({
        error: 'Unauthorized',
        message: 'Firebase ID token has expired. Please refresh the token on the client.',
      });
    }

    console.error(`[Auth] Token verification failed: ${error.message}`);
    return res.status(401).json({
      error: 'Unauthorized',
      message: 'Invalid or malformed Firebase ID token.',
    });
  }
};
