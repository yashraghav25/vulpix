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
    console.log('SSE Stream request received, body:', JSON.stringify(req.body).substring(0, 200));
    // Frontend sends CamelCase; Backend/Orchestrator uses SnakeCase
    let { input, prompt, message, thread_id, threadId, user_id, userId, dataset_url, datasetUrl } = req.body;
    
    // Normalize variables
    const finalInput = input || prompt || message;
    let finalThreadId = thread_id || threadId;
    const finalUserId = user_id || userId;
    const finalDatasetUrl = dataset_url || datasetUrl;

    if (finalInput) {
        // 0. Ensure Thread Exists
        if (finalThreadId) {
            try {
                const existingChat = await chatController.db.getChat(finalThreadId);
                if (!existingChat) {
                    console.log(`Thread ${finalThreadId} not found, creating it...`);
                    await chatController.db.createChat(finalUserId || 'anonymous', finalInput.substring(0, 50), finalThreadId);
                }
            } catch (err) {
                console.error('Failed to check/create thread:', err);
                // Fallback to creating a new one if it failed (e.g. invalid UUID format if we were following strictly)
            }
        } else {
            const chat = await chatController.db.createChat(finalUserId || 'anonymous', finalInput.substring(0, 50));
            finalThreadId = chat.id;
        }

        // 1. Save User Message
        if (finalThreadId && finalInput) {
        // Enforce Daily Limit (Strict)
        const { count, oldestInWindow } = await chatController.db.getDailyChatCount(finalUserId || 'anonymous');
        if (count >= 10) {
            const resetTime = new Date(oldestInWindow.getTime() + 24 * 60 * 60 * 1000);
            return res.status(429).json({ 
                error: 'Daily limit reached', 
                message: 'You have reached the daily limit. Please try again later.',
                resetTime: resetTime.toISOString()
            });
        }

        try {
            await chatController.db.saveMessage(finalThreadId, 'user', finalInput, 'text', { datasetUrl: finalDatasetUrl });
            
            // 1.5 Save Uploaded Dataset as Artifact if present
            if (finalDatasetUrl) {
                const name = 'Uploaded Dataset'; 
                await chatController.db.saveArtifact(finalThreadId, 'uploaded_dataset', name, finalDatasetUrl, { source: 'user_upload' });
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
      data: {
        input: finalInput,
        thread_id: finalThreadId,
        user_id: finalUserId,
        dataset_url: finalDatasetUrl
      },
      responseType: 'stream',
      timeout: 300000, // 5 minutes
    });

    let assistantResponse = "";
    let aggregatedDatasets = {};
    let aggregatedArtifacts = {};
    let aggregatedWorkflowSteps = [];
    let aggregatedConsultantAdvice = "";
    let sseBuffer = ""; // Buffer to accumulate partial SSE events across TCP chunks

    // Pipe the stream to client AND intercept for persistence
    response.data.on('data', (chunk) => {
      res.write(chunk);
      
      // Accumulate chunks into a buffer for proper SSE parsing
      sseBuffer += chunk.toString();
      
      // Split on double-newline (SSE event boundary)
      const events = sseBuffer.split('\n\n');
      // Keep the last segment (may be incomplete) in the buffer
      sseBuffer = events.pop() || '';

      for (const eventStr of events) {
        const trimmed = eventStr.trim();
        if (!trimmed.startsWith('data: ')) continue;

        try {
            const data = JSON.parse(trimmed.substring(6));
            if (data.type === 'response') {
                console.log('[SSE] Captured response event, content length:', (data.content || '').length);
                assistantResponse = data.content;
                if (data.datasets) aggregatedDatasets = data.datasets;
                if (data.artifacts) aggregatedArtifacts = data.artifacts;
                if (data.workflow_steps) aggregatedWorkflowSteps = data.workflow_steps;
                if (data.consultant_advice) aggregatedConsultantAdvice = data.consultant_advice;
            }
            if (data.type === 'plan' && data.steps) {
                aggregatedWorkflowSteps = data.steps.map(s => ({
                    tool_name: s.tool_name,
                    description: s.description,
                    status: 'pending',
                }));
            }
            if (data.type === 'step') {
                const idx = data.step_index;
                if (aggregatedWorkflowSteps[idx]) {
                    aggregatedWorkflowSteps[idx] = {
                        ...aggregatedWorkflowSteps[idx],
                        status: data.status || 'completed',
                        output_summary: data.output_summary,
                        elapsed_ms: data.elapsed_ms,
                        metrics: data.metrics,
                    };
                }
            }
            if (data.type === 'consultant_advice') {
                aggregatedConsultantAdvice = data.content || '';
            }
        } catch (e) {
            // parse error on a complete event — log for debugging
            console.warn('[SSE] Failed to parse complete SSE event:', trimmed.substring(0, 100));
        }
      }
    });

    response.data.on('end', async () => {
      // 2. Save Assistant Message on completion
      console.log('[SSE] Stream ended. finalThreadId:', finalThreadId, 'assistantResponse length:', (assistantResponse || '').length);
      if (finalThreadId && assistantResponse) {
        console.log('[SSE] Saving assistant message to DB...');
        try {
            await chatController.db.saveMessage(finalThreadId, 'assistant', assistantResponse, 'text', {
                datasets: aggregatedDatasets,
                artifacts: aggregatedArtifacts,
                workflow_steps: aggregatedWorkflowSteps.length > 0 ? aggregatedWorkflowSteps : undefined,
                consultant_advice: aggregatedConsultantAdvice || undefined,
            });
            
             // Save Artifacts explicitly
            if (aggregatedArtifacts) {
                for (const [key, art] of Object.entries(aggregatedArtifacts)) {
                    await chatController.db.saveArtifact(finalThreadId, art.type || 'file', art.name, art.url, art);
                }
            }
            
            // Save Datasets explicitly
            if (aggregatedDatasets) {
                for (const [key, ds] of Object.entries(aggregatedDatasets)) {
                    await chatController.db.saveArtifact(finalThreadId, 'dataset', ds.name || key, ds.url, ds);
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

    } else {
        return res.status(400).json({ error: 'Input is required' });
    }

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
