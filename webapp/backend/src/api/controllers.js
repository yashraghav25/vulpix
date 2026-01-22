const db = require('../db');
const orchestrator = require('../clients/orchestrator');
const { v4: uuidv4 } = require('uuid');



const chatController = {
  validateAuth: async (req, res) => {
    const { uid, email } = req.body;
    const authHeader = req.headers.authorization;

    // Check if authorization header exists
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      return res.status(401).json({ error: 'No authorization token provided' });
    }

    // For now, we'll accept any Firebase-authenticated user
    if (!uid || !email) {
      return res.status(400).json({ error: 'Missing uid or email' });
    }

    try {
      // Ensure user exists in database
      await db('users')
        .insert({ id: uid, email })
        .onConflict('id')
        .merge(['email']);

      res.status(200).json({ 
        authorized: true, 
        user: { uid, email } 
      });
    } catch (error) {
      console.error('Auth validation error:', error);
      res.status(500).json({ error: 'Failed to validate user' });
    }
  },

  handleChat: async (req, res) => {
    const { userId, threadId, prompt, datasetUrl } = req.body;

    if (!userId || !threadId || !prompt) {
      return res.status(400).json({ error: 'Missing required fields: userId, threadId, or prompt' });
    }

    try {
      // 1. Ensure user exists
      await db('users').insert({ id: userId, email: req.body.email || 'user@example.com' }).onConflict('id').ignore();

      // 2. Ensure thread exists or update it
      await db('threads').insert({ 
        id: threadId, 
        userId, 
        title: prompt.substring(0, 50),
        initialDatasetUrl: datasetUrl || null
      }).onConflict('id').merge(['updatedAt']);

      // 3. Save user message
      const userMessageId = uuidv4();
      await db('messages').insert({
        id: userMessageId,
        threadId,
        role: 'user',
        content: prompt
      });

      // 4. Call Orchestrator
      // Real GCS URLs are universally accessible, no need to rewrite for internal network
      const agentResponse = await orchestrator.chat({ userId, threadId, prompt, datasetUrl });

      // 5. Save assistant message
      const assistantMessageId = uuidv4();
      await db('messages').insert({
        id: assistantMessageId,
        threadId,
        role: 'assistant',
        content: agentResponse.response
      });

      // 6. Save artifacts and datasets if any
      const itemsToInsert = [];

      if (agentResponse.artifacts) {
        Object.values(agentResponse.artifacts).forEach(art => {
          itemsToInsert.push({
            id: art.id,
            threadId,
            name: art.name,
            type: art.type || 'artifact',
            url: art.url,
            description: art.description || '',
            metadata: art.metadata ? JSON.stringify(art.metadata) : null,
            row_count: art.row_count || null,
            column_count: art.column_count || null,
            source_tool: art.source_tool || null
          });
        });
      }

      if (agentResponse.datasets) {
        Object.values(agentResponse.datasets).forEach(ds => {
          itemsToInsert.push({
            id: ds.id,
            threadId,
            name: ds.name,
            type: 'dataset',
            url: ds.url,
            description: ds.description || '',
            metadata: ds.metadata ? JSON.stringify(ds.metadata) : null, // Datasets might also have metadata
            row_count: ds.row_count || null,
            column_count: ds.column_count || null,
            source_tool: ds.source_tool || null
          });
        });
      }

      if (itemsToInsert.length > 0) {
        await db('artifacts').insert(itemsToInsert).onConflict('id').merge();
      }

      // 7. Return clean response
      res.json({
        content: agentResponse.response,
        threadId,
        datasets: agentResponse.datasets,
        artifacts: agentResponse.artifacts,
        workflow_steps: agentResponse.workflow_steps
      });

    } catch (error) {
      console.error('Chat API Error:', error);
      res.status(500).json({ error: 'Internal server error during chat processing' });
    }
  },

  getHistory: async (req, res) => {
    const { threadId } = req.params;
    try {
      const messages = await db('messages')
        .where({ threadId })
        .orderBy('timestamp', 'asc');
      
      const artifacts = await db('artifacts')
        .where({ threadId });

      res.json({ messages, artifacts });
    } catch (error) {
      console.error('History API Error:', error);
      res.status(500).json({ error: 'Failed to fetch thread history' });
    }
  },

  getThreads: async (req, res) => {
    const { userId } = req.params;
    try {
      const threads = await db('threads')
        .where({ userId })
        .orderBy('updatedAt', 'desc');
      res.json(threads);
    } catch (error) {
      console.error('Threads API Error:', error);
      res.status(500).json({ error: 'Failed to fetch user threads' });
    }
  },

  getDatasets: async (req, res) => {
    const { userId } = req.params;
    try {
      const datasets = await db('artifacts')
        .join('threads', 'artifacts.threadId', '=', 'threads.id')
        .where('threads.userId', userId)
        .andWhere('artifacts.type', 'dataset')
        .select('artifacts.*');
      res.json(datasets);
    } catch (error) {
      console.error('Datasets API Error:', error);
      res.status(500).json({ error: 'Failed to fetch user datasets' });
    }
  }
};

module.exports = chatController;
