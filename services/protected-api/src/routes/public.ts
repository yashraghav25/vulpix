import { Router, Request, Response } from 'express';

const router = Router();

/**
 * @route GET /health
 * @desc Public health check endpoint
 */
router.get('/health', (req: Request, res: Response) => {
  res.status(200).json({ status: 'ok', timestamp: new Date().toISOString() });
});

export default router;
