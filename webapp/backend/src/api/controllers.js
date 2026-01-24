const axios = require('axios');
const db = require('../db/service');
exports.db = db;

const ORCHESTRATOR_URL = process.env.ORCHESTRATOR_URL || 'http://orchestrator:8000';

exports.validateAuth = (req, res) => {
  // Simple mock auth validation for now
  res.json({ valid: true, user: { id: 'test-user', name: 'Test User' } });
};

exports.handleChat = async (req, res) => {
  try {
    // Frontend sends 'prompt', but we used 'message'. Allow both.
    const { message, prompt, userId, threadId, datasetUrl } = req.body;
    const userMessage = message || prompt;

    if (!userMessage) {
      return res.status(400).json({ error: 'Message (or prompt) is required' });
    }

    // 1. Create or Retrieval of Thread
    let currentThreadId = threadId;
    
    if (currentThreadId) {
      const existingChat = await db.getChat(currentThreadId);
      if (!existingChat) {
        console.warn(`Thread ${currentThreadId} not found. Creating new thread.`);
        currentThreadId = null;
      }
    }

    if (!currentThreadId) {
      const chat = await db.createChat(userId || 'anonymous', userMessage.substring(0, 50));
      currentThreadId = chat.id;
    }

    // 2. Save User Message
    await db.saveMessage(currentThreadId, 'user', userMessage, 'text', { datasetUrl });

    // 2.5 Save Uploaded Dataset as Artifact if present
    if (datasetUrl) {
        // We don't have the filename handy here unless passed, allow simple default
        const name = 'Uploaded Dataset'; 
        await db.saveArtifact(currentThreadId, 'uploaded_dataset', name, datasetUrl, { source: 'user_upload' });
    }

    console.log(`Sending message to orchestrator for thread ${currentThreadId}`);

    // 3. Call Orchestrator
    const response = await axios.post(`${ORCHESTRATOR_URL}/v1/chat`, {
      input: userMessage,
      thread_id: currentThreadId,
      user_id: userId,
      dataset_url: datasetUrl // Pass the dataset URL to orchestrator
    });

    const orchestratorData = response.data;
    const botResponse = orchestratorData.response || "I processed your request.";

    // 4. Save Bot Response
    const botMsg = await db.saveMessage(currentThreadId, 'assistant', botResponse, 'text', {
      artifacts: orchestratorData.artifacts,
      datasets: orchestratorData.datasets,
      workflow_steps: orchestratorData.workflow_steps
    });

    // 5. Save Artifacts and Datasets explicitly
    if (orchestratorData.artifacts) {
      for (const [key, art] of Object.entries(orchestratorData.artifacts)) {
        await db.saveArtifact(currentThreadId, art.type || 'file', art.name, art.url, art);
      }
    }
    
    if (orchestratorData.datasets) {
        for (const [key, ds] of Object.entries(orchestratorData.datasets)) {
            // Save as type 'dataset'
            await db.saveArtifact(currentThreadId, 'dataset', ds.name || key, ds.url, ds);
        }
    }

    res.json({
      response: botResponse,
      threadId: currentThreadId,
      artifacts: orchestratorData.artifacts,
      datasets: orchestratorData.datasets,
      workflow_steps: orchestratorData.workflow_steps
    });

  } catch (error) {
    console.error('Chat Error:', error.message);
    res.status(500).json({ 
      error: 'Failed to process chat request',
      details: error.message
    });
  }
};

exports.getHistory = async (req, res) => {
  try {
    const { threadId } = req.params;
    const messages = await db.getMessages(threadId);
    
    // Also fetch artifacts for this thread
    const artifacts = await db.getArtifacts(threadId);
    
    res.json({ messages, artifacts });
  } catch (error) {
    console.error('Get History Error:', error.message);
    res.status(500).json({ error: 'Failed to fetch history' });
  }
};

exports.getThreads = async (req, res) => {
  try {
    const { userId } = req.params;
    const chats = await db.getChats(userId);
    // Return array directly to match frontend chatService expectation
    res.json(chats);
  } catch (error) {
    console.error('Get Threads Error:', error.message);
    res.status(500).json({ error: 'Failed to fetch threads' });
  }
};

exports.getDatasets = async (req, res) => {
  try {
    const { userId } = req.params;
    const datasets = await db.getUserDatasets(userId);
    res.json(datasets);
  } catch (error) {
    console.error('Get Datasets Error:', error.message);
    res.status(500).json({ error: 'Failed to fetch datasets' });
  }
};

exports.listArtifacts = async (req, res) => {
  try {
    const { userId } = req.params;
    const artifacts = await db.getUserArtifacts(userId);
    res.json(artifacts);
  } catch (error) {
    console.error('List Artifacts Error:', error.message);
    res.status(500).json({ error: 'Failed to fetch artifacts' });
  }
};

exports.createThread = async (req, res) => {
  try {
    const { userId, title } = req.body;
    if (!userId) return res.status(400).json({ error: 'userId is required' });
    
    const chat = await db.createChat(userId, title || 'New Chat');
    res.json({ id: chat.id });
  } catch (error) {
    console.error('Create Thread Error:', error.message);
    res.status(500).json({ error: 'Failed to create thread' });
  }
};
