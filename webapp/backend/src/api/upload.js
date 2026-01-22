const { Storage } = require('@google-cloud/storage');
const multer = require('multer');
const path = require('path');

// Initialize GCS client
const storage = new Storage({
  keyFilename: process.env.GOOGLE_APPLICATION_CREDENTIALS || '/app/secrets/gcs-key.json',
  projectId: 'genuity-vulpix'
});

const bucketName = process.env.GCS_BUCKET || 'vulpix-beta-datasets';
const bucket = storage.bucket(bucketName);

// Configure multer for memory storage
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { 
    fileSize: 100 * 1024 * 1024 // 100MB limit
  },
  fileFilter: (req, file, cb) => {
    const allowedExtensions = ['.csv', '.parquet', '.xlsx', '.xls'];
    const ext = path.extname(file.originalname).toLowerCase();
    
    if (allowedExtensions.includes(ext)) {
      cb(null, true);
    } else {
      cb(new Error('Invalid file type. Only CSV, Parquet, and Excel files are allowed.'));
    }
  }
});

/**
 * Upload file to GCS bucket
 * @param {Object} file - Multer file object
 * @param {string} userId - User ID for organizing files
 * @returns {Promise<string>} - Public URL of uploaded file
 */
async function uploadToGCS(file, userId) {
  try {
    const timestamp = Date.now();
    const safeFilename = file.originalname.replace(/[^a-zA-Z0-9.-]/g, '_');
    const filename = `${userId}/${timestamp}-${safeFilename}`;
    
    console.log(`Uploading file: ${filename} to bucket: ${bucketName}`);
    
    const blob = bucket.file(filename);
    
    // Upload file buffer to GCS
    await blob.save(file.buffer, {
      metadata: {
        contentType: file.mimetype,
        metadata: {
          originalName: file.originalname,
          uploadedBy: userId,
          uploadedAt: new Date().toISOString()
        }
      },
      resumable: false // For files < 5MB, non-resumable is faster
    });

    // For local fake-gcs-server, construct emulator URL
    // For production GCS, use public URL or signed URL
    const storageEmulatorHost = process.env.STORAGE_EMULATOR_HOST;
    
    let publicUrl;
    if (storageEmulatorHost) {
      // Local development with fake-gcs-server
      // Use localhost for browser access, not internal Docker hostname
      publicUrl = `http://localhost:4443/download/storage/v1/b/${bucketName}/o/${encodeURIComponent(filename)}?alt=media`;
    } else {
      // Production GCS
      // NOTE: We do NOT call blob.makePublic() because it fails if "Uniform Bucket-Level Access" is enabled.
      // The user must configure the bucket to be public via IAM (Storage Object Viewer -> allUsers) 
      // or use Signed URLs if privacy is required.
      publicUrl = `https://storage.googleapis.com/${bucketName}/${filename}`;
    }

    console.log(`File uploaded successfully: ${publicUrl}`);
    return publicUrl;
    
  } catch (error) {
    console.error('GCS Upload Error:', error);
    throw new Error(`Failed to upload file to GCS: ${error.message}`);
  }
}

module.exports = {
  upload,
  uploadToGCS
};
