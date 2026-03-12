const knex = require('knex')(require('../../knexfile'));
const { v4: uuidv4 } = require('uuid');

const db = {
  // --- Chat Operations ---
  createChat: async (userId, title = 'New Chat', id = null) => {
    const chatId = id || uuidv4();
    await knex('chats').insert({
      id: chatId,
      user_id: userId,
      title
    });
    return { id: chatId, user_id: userId, title };
  },

  getChats: async (userId) => {
    return knex('chats')
      .where({ user_id: userId })
      .orderBy('created_at', 'desc');
  },

  getChat: async (chatId) => {
    return knex('chats').where({ id: chatId }).first();
  },

  // --- Message Operations ---
  saveMessage: async (chatId, role, content, type = 'text', metadata = {}) => {
    const id = uuidv4();
    const message = {
      id,
      chat_id: chatId,
      role, // 'user' or 'assistant'
      content,
      type,
      metadata: JSON.stringify(metadata)
    };
    await knex('messages').insert(message);
    return message;
  },

  getMessages: async (chatId) => {
    const messages = await knex('messages')
      .where({ chat_id: chatId })
      .orderBy('created_at', 'asc');
    
    // Parse metadata
    return messages.map(msg => ({
      ...msg,
      metadata: typeof msg.metadata === 'string' ? JSON.parse(msg.metadata) : msg.metadata
    }));
  },

  // --- Artifact/Dataset Operations ---
  saveArtifact: async (chatId, type, name, url, metadata = {}) => {
    const id = uuidv4();
    await knex('artifacts').insert({
      id,
      chat_id: chatId,
      type,
      name,
      url,
      metadata: JSON.stringify(metadata)
    });
  },
  
  getArtifacts: async (chatId) => {
    const artifacts = await knex('artifacts').where({ chat_id: chatId });
     // Parse metadata
     return artifacts.map(art => ({
      ...art,
      metadata: typeof art.metadata === 'string' ? JSON.parse(art.metadata) : art.metadata
    }));
  },

  getUserDatasets: async (userId) => {
    // Join artifacts with chats to filter by user_id and type='dataset'
    const datasets = await knex('artifacts')
      .join('chats', 'artifacts.chat_id', 'chats.id')
      .where('chats.user_id', userId)
      .andWhere(function() {
        this.where('artifacts.type', 'dataset')
            .orWhere('artifacts.type', 'uploaded_dataset'); 
      })
      .select('artifacts.*'); // Select only artifact columns

    return datasets.map(d => ({
        ...d,
        metadata: typeof d.metadata === 'string' ? JSON.parse(d.metadata) : d.metadata
    }));
  },

  getUserArtifacts: async (userId) => {
    const artifacts = await knex('artifacts')
      .join('chats', 'artifacts.chat_id', 'chats.id')
      .where('chats.user_id', userId)
      .whereNotIn('artifacts.type', ['dataset', 'uploaded_dataset'])
      .select('artifacts.*');

    return artifacts.map(a => ({
        ...a,
        metadata: typeof a.metadata === 'string' ? JSON.parse(a.metadata) : a.metadata
    }));
  },

  getDailyChatCount: async (userId) => {
    const result = await knex('messages')
      .join('chats', 'messages.chat_id', 'chats.id')
      .where('chats.user_id', userId)
      .andWhere('messages.role', 'user')
      .andWhereRaw("messages.created_at > NOW() - INTERVAL '24 HOURS'")
      .select(knex.raw('count(messages.id) as count'), knex.raw('min(messages.created_at) as oldest_in_window'))
      .first();
    
    return {
        count: parseInt(result.count || 0, 10),
        oldestInWindow: result.oldest_in_window ? new Date(result.oldest_in_window) : null
    };
  }
};

module.exports = db;
