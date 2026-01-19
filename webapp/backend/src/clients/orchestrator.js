const axios = require('axios');

const ORCHESTRATOR_URL = process.env.ORCHESTRATOR_URL || 'http://orchestrator:8000';

const orchestratorClient = {
  chat: async (payload) => {
    try {
      const response = await axios.post(`${ORCHESTRATOR_URL}/v1/chat`, {
        input: payload.prompt,
        thread_id: payload.threadId,
        user_id: payload.userId,
        dataset_url: payload.datasetUrl
      });
      return response.data;
    } catch (error) {
      console.error('Orchestrator API Error:', error.response?.data || error.message);
      throw new Error('Failed to communicate with Orchestrator');
    }
  }
};

module.exports = orchestratorClient;
