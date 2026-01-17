import { Router, Response } from 'express';
import { verifyToken } from '../middleware/authMiddleware';
import { AuthRequest } from '../types/auth';

const router = Router();

// Apply auth middleware to all routes in this router
router.use(verifyToken);

/**
 * @route GET /api/user-profile
 * @desc Returns current authenticated user profile
 */
router.get('/user-profile', (req: AuthRequest, res: Response) => {
  res.status(200).json({
    message: 'User profile retrieved successfully',
    user: req.user,
  });
});

/**
 * @route POST /api/auth/validate
 * @desc Validates if the authenticated user is allowed to access Vulpix
 */
router.post('/auth/validate', async (req: AuthRequest, res: Response) => {
  try {
    const { uid, email } = req.user!;

    // TODO: Add your internal database check here
    // Example:
    // const userDoc = await adminDb.collection('authorized_users').doc(uid).get();
    // if (!userDoc.exists) { return res.status(403).json({ authorized: false, message: 'User not authorized for Vulpix' }); }

    // For now, we assume all authenticated users with valid tokens are authorized
    console.log(`[Auth] Validating Vulpix access for: ${email || uid}`);
    
    res.status(200).json({ 
      authorized: true,
      uid,
      email 
    });
  } catch (error) {
    console.error('[Auth] Validation error:', error);
    res.status(500).json({ error: 'Internal Server Error', authorized: false });
  }
});

/**
 * @route GET /api/protected-data
 * @desc Returns mock protected business data
 */
router.get('/protected-data', (req: AuthRequest, res: Response) => {
  res.status(200).json({
    message: 'Protected data retrieved successfully',
    data: {
      stats: {
        activeDatasets: 12,
        totalRowsSynthesized: 1250000,
        securityCompliance: '98%',
      },
      recentActivity: [
        { id: 1, action: 'Dataset Created', timestamp: '2024-01-16T12:00:00Z' },
        { id: 2, action: 'Policy Updated', timestamp: '2024-01-16T10:30:00Z' },
      ],
    },
    requestedBy: req.user?.email,
  });
});

export default router;
