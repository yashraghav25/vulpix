const express = require('express');
const router = express.Router();
const chatController = require('./controllers');
const { upload, uploadToGCS } = require('./upload');
const axios = require('axios');

const ORCHESTRATOR_URL = process.env.ORCHESTRATOR_URL || 'http://orchestrator:8000';

// Auth routes
router.post('/auth/validate', chatController.validateAuth);

// Upload route
router.post('/upload', upload.single('file'), async (req, res) => {
  try {
    if (!req.file) {
      return res.status(400).json({ error: 'No file uploaded' });
    }

    const userId = req.body.userId;
    if (!userId) {
      return res.status(400).json({ error: 'userId is required' });
    }

    console.log(`Uploading file: ${req.file.originalname} for user: ${userId}`);

    const url = await uploadToGCS(req.file, userId);

    res.json({
      success: true,
      url,
      filename: req.file.originalname,
      size: req.file.size,
      mimetype: req.file.mimetype
    });
  } catch (error) {
    console.error('Upload API Error:', error);
    res.status(500).json({
      error: 'Failed to upload file',
      message: error.message
    });
  }
});

// Chat routes
router.post('/chat', chatController.handleChat);
router.get('/history/:threadId', chatController.getHistory);
router.get('/threads/:userId', chatController.getThreads);
router.get('/datasets/:userId', chatController.getDatasets);

// SSE Streaming route - proxies to orchestrator
router.post('/chat/stream', async (req, res) => {
  try {
    console.log('SSE Stream request received');

    // Set SSE headers
    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');
    res.setHeader('X-Accel-Buffering', 'no');

    // Forward request to orchestrator
    const response = await axios({
      method: 'post',
      url: `${ORCHESTRATOR_URL}/v1/chat/stream`,
      data: req.body,
      responseType: 'stream',
      timeout: 300000, // 5 minutes
    });

    // Pipe the stream to client
    response.data.on('data', (chunk) => {
      res.write(chunk);
    });

    response.data.on('end', () => {
      res.end();
    });

    response.data.on('error', (err) => {
      console.error('Stream error:', err);
      res.write(`data: ${JSON.stringify({ type: 'error', message: 'Stream interrupted' })}\n\n`);
      res.end();
    });

    // Handle client disconnect
    req.on('close', () => {
      response.data.destroy();
    });

  } catch (error) {
    console.error('SSE Proxy Error:', error.message);
    res.write(`data: ${JSON.stringify({ type: 'error', message: 'Failed to connect to orchestrator' })}\n\n`);
    res.end();
  }
});

module.exports = router;
