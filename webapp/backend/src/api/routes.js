const express = require('express');
const router = express.Router();
const chatController = require('./controllers');
const { upload, uploadToGCS } = require('./upload');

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

module.exports = router;
