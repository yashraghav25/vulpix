import os
import json
import logging
from typing import List, Dict, Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

class WorkflowRetriever:
    """
    Lightweight RAG Retriever for Orchestrator Few-Shot Training.
    Loads the 500+ generated workflows at startup and uses TF-IDF to instantly 
    find the 10 most relevant examples for a user's live prompt.
    """
    def __init__(self, json_path: str = "/data/workflows.json"):
        self.workflows: List[Dict[str, Any]] = []
        self.vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
        self.tfidf_matrix = None
        self.is_ready = False
        
        # Load and index data
        self._load_data(json_path)
        
    def _load_data(self, json_path: str):
        if not os.path.exists(json_path):
            logger.warning(f"Workflow retrieval skipped: Dataset not found at {json_path}")
            return
            
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                self.workflows = json.load(f)
                
            if not self.workflows:
                return
                
            # Extract just the user prompts to build the semantic space
            prompts = [item.get("user_prompt", "") for item in self.workflows]
            
            # Fit TF-IDF on all 500 training examples
            self.tfidf_matrix = self.vectorizer.fit_transform(prompts)
            self.is_ready = True
            logger.info(f"Successfully indexed {len(self.workflows)} workflow examples for RAG.")
            
        except Exception as e:
            logger.error(f"Failed to initialize WorkflowRetriever: {e}")

    def get_relevant_few_shots(self, current_prompt: str, k: int = 10) -> str:
        """
        Find the top k most mathematically similar routing examples.
        Returns a formatted JSON string of the examples to be injected straight into the LLM prompt.
        """
        if not self.is_ready or not self.workflows:
            return "[]"
            
        try:
            # Vectorize the incoming user prompt
            query_vec = self.vectorizer.transform([current_prompt])
            
            # Calculate cosine similarity against all 500 stored prompts instantly
            similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
            
            # Get the indices of the top K most similar prompts
            top_indices = np.argsort(similarities)[-k:][::-1]
            
            # Extract those specific workflow objects
            top_examples = [self.workflows[i] for i in top_indices if similarities[i] > 0.05] # Require at least a tiny bit of match
            
            # If no good matches, just return the exact first K to ensure it always has boundary training
            if not top_examples:
                 top_examples = self.workflows[:k]
                 
            # Strip the 'id' field as it's irrelevant to the LLM
            clean_examples = []
            for ex in top_examples:
                clean_examples.append({
                    "user_prompt": ex.get("user_prompt"),
                    "workflow": ex.get("workflow")
                })
                
            return json.dumps(clean_examples, indent=2)
            
        except Exception as e:
            logger.error(f"Error during RAG retrieval: {e}")
            return "[]"

# Singleton instance initialized on startup          
workflow_retriever = WorkflowRetriever()
