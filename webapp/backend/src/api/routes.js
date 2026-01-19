const express = require('express');
const router = express.Router();
const chatController = require('./controllers');

router.post('/chat', chatController.handleChat);
router.get('/history/:threadId', chatController.getHistory);
router.get('/threads/:userId', chatController.getThreads);
router.get('/datasets/:userId', chatController.getDatasets);

module.exports = router;
