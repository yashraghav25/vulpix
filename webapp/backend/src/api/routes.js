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
router.post('/threads', chatController.createThread); // New lightweight thread creation
router.get('/history/:threadId', chatController.getHistory);
router.get('/threads/:userId', chatController.getThreads);
router.get('/datasets/:userId', chatController.getDatasets);
router.get('/artifacts/:userId', chatController.listArtifacts);

// SSE Streaming route - proxies to orchestrator
router.post('/chat/stream', async (req, res) => {
  try {
    console.log('SSE Stream request received');
    const { input, thread_id, user_id, dataset_url } = req.body;

    // 1. Save User Message
    if (thread_id && input) {
        // Enforce Daily Limit (Strict)
        const { count, oldestInWindow } = await chatController.db.getDailyChatCount(user_id || 'anonymous');
        if (count >= 10) {
            const resetTime = new Date(oldestInWindow.getTime() + 24 * 60 * 60 * 1000);
            return res.status(429).json({ 
                error: 'Daily limit reached', 
                message: 'You have reached the daily limit. Please try again later.',
                resetTime: resetTime.toISOString()
            });
        }

        try {
            await chatController.db.saveMessage(thread_id, 'user', input, 'text', { datasetUrl: dataset_url });
            
            // 1.5 Save Uploaded Dataset as Artifact if present
            if (dataset_url) {
                const name = 'Uploaded Dataset'; 
                await chatController.db.saveArtifact(thread_id, 'uploaded_dataset', name, dataset_url, { source: 'user_upload' });
            }
        } catch (dbError) {
            console.error('Failed to save user message during stream:', dbError);
        }
    }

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

    let assistantResponse = "";
    let aggregatedDatasets = {};
    let aggregatedArtifacts = {};

    // Pipe the stream to client AND intercept for persistence
    response.data.on('data', (chunk) => {
      res.write(chunk);
      
      // Attempt to parse chunk to capture final response
      // Chunks are "data: {...}\n\n"
      const lines = chunk.toString().split('\n\n');
      for (const line of lines) {
        if (line.startsWith('data: ')) {
            try {
                const data = JSON.parse(line.substring(6));
                if (data.type === 'response') {
                    assistantResponse = data.content;
                    if (data.datasets) aggregatedDatasets = data.datasets;
                    if (data.artifacts) aggregatedArtifacts = data.artifacts;
                }
            } catch (e) {
                // partial chunk or parse error, ignore
            }
        }
      }
    });

    response.data.on('end', async () => {
      // 2. Save Assistant Message on completion
      if (thread_id && assistantResponse) {
        try {
            await chatController.db.saveMessage(thread_id, 'assistant', assistantResponse, 'text', {
                datasets: aggregatedDatasets,
                artifacts: aggregatedArtifacts
            });
            
             // Save Artifacts explicitly
            if (aggregatedArtifacts) {
                for (const [key, art] of Object.entries(aggregatedArtifacts)) {
                    await chatController.db.saveArtifact(thread_id, art.type || 'file', art.name, art.url, art);
                }
            }
            
            // Save Datasets explicitly
            if (aggregatedDatasets) {
                for (const [key, ds] of Object.entries(aggregatedDatasets)) {
                    await chatController.db.saveArtifact(thread_id, 'dataset', ds.name || key, ds.url, ds);
                }
            }

        } catch (dbError) {
             console.error('Failed to save assistant message after stream:', dbError);
        }
      }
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
    if (!res.headersSent) {
        res.status(500).json({ error: 'Failed to connect to orchestrator' });
    } else {
        res.write(`data: ${JSON.stringify({ type: 'error', message: 'Failed to connect to orchestrator' })}\n\n`);
        res.end();
    }
  }
});

module.exports = router;
