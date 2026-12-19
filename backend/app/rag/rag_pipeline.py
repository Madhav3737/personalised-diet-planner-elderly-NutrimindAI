import os
import glob
import logging
import pickle
import numpy as np
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# Try importing FAISS, fallback to NumPy Cosine Similarity Vector Store if FAISS fails
try:
    import faiss
    FAISS_AVAILABLE = True
    logger.info("FAISS library imported successfully.")
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS library not found. Falling back to NumPy-based Cosine Similarity Vector Store.")

# Try importing sentence_transformers. Do not silently rank with mock embeddings.
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
    logger.info("SentenceTransformers imported successfully.")
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning(
        "SentenceTransformers not found. Semantic ranking is disabled; keyword fallback over documents will be used."
    )

class LocalEmbedder:
    """Wrapper around SentenceTransformer. Unavailable models do not emit mock vectors."""
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = None
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                # Load sentence transformer model locally
                self.model = SentenceTransformer(model_name)
                logger.info(f"Loaded embedding model: {model_name}")
            except Exception as e:
                logger.error(
                    f"Error loading SentenceTransformer: {e}. Semantic ranking is disabled; keyword fallback will be used."
                )
                self.model = None
        else:
            logger.warning(
                "HARD WARNING: SentenceTransformer is unavailable. Demo retrieval will not use mock embeddings."
            )

    @property
    def available(self) -> bool:
        return self.model is not None

    def encode(self, texts: List[str]) -> np.ndarray:
        if not self.model:
            raise RuntimeError(
                "SentenceTransformer is unavailable. Semantic embeddings cannot be generated."
            )
        return self.model.encode(texts, convert_to_numpy=True)


class SimpleVectorStore:
    """A clean NumPy-based Vector Store for fallback when FAISS is unavailable."""
    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.vectors: List[np.ndarray] = []
        self.metadata: List[Dict[str, Any]] = []

    def add(self, vectors: np.ndarray, metadata: List[Dict[str, Any]]):
        for i, vec in enumerate(vectors):
            self.vectors.append(vec / (np.linalg.norm(vec) or 1.0))
            self.metadata.append(metadata[i])

    def search(self, query_vector: np.ndarray, k: int = 3) -> List[Dict[str, Any]]:
        if not self.vectors:
            return []
        
        q_vec = query_vector / (np.linalg.norm(query_vector) or 1.0)
        matrix = np.array(self.vectors)
        # Cosine similarity is dot product when vectors are normalized
        similarities = np.dot(matrix, q_vec)
        
        # Sort indices by similarity descending
        top_k_indices = np.argsort(similarities)[::-1][:k]
        
        results = []
        for idx in top_k_indices:
            results.append({
                "score": float(similarities[idx]),
                "metadata": self.metadata[idx]
            })
        return results

    def save(self, file_path: str):
        with open(file_path, "wb") as f:
            pickle.dump((self.vectors, self.metadata), f)

    def load(self, file_path: str):
        with open(file_path, "rb") as f:
            self.vectors, self.metadata = pickle.load(f)


class RAGPipeline:
    def __init__(self, documents_dir: str = "./documents", vector_db_dir: str = "./embeddings"):
        self.documents_dir = documents_dir
        self.vector_db_dir = vector_db_dir
        self.embedder = LocalEmbedder()
        self.index = None
        self.metadata_store: List[Dict[str, Any]] = []
        
        # Create directories if they don't exist
        os.makedirs(self.documents_dir, exist_ok=True)
        os.makedirs(self.vector_db_dir, exist_ok=True)
        
        self.dimension = 384 # Dimension for all-MiniLM-L6-v2

        # Initialize vector store representation
        if FAISS_AVAILABLE:
            self.faiss_index = faiss.IndexFlatIP(self.dimension) # Inner product similarity (equivalent to cosine when normalized)
        else:
            self.numpy_store = SimpleVectorStore(self.dimension)

    def chunk_text(self, text: str, chunk_size: int = 800, chunk_overlap: int = 200) -> List[str]:
        """Splits document text into overlapping chunks recursively based on paragraph breaks."""
        paragraphs = text.split("\n\n")
        chunks = []
        current_chunk = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            if len(current_chunk) + len(para) <= chunk_size:
                current_chunk += para + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                # Handle paragraphs larger than chunk_size by splitting on sentences
                if len(para) > chunk_size:
                    sentences = para.replace(". ", ".\n").split("\n")
                    sub_chunk = ""
                    for sent in sentences:
                        if len(sub_chunk) + len(sent) <= chunk_size:
                            sub_chunk += sent + " "
                        else:
                            if sub_chunk:
                                chunks.append(sub_chunk.strip())
                            sub_chunk = sent + " "
                    current_chunk = sub_chunk
                else:
                    current_chunk = para + "\n\n"
        
        if current_chunk:
            chunks.append(current_chunk.strip())

        if chunk_overlap and chunk_overlap > 0 and len(chunks) > 1:
            overlapped = [chunks[0]]
            for i in range(1, len(chunks)):
                prev = chunks[i - 1]
                overlap_text = prev[-chunk_overlap:] if len(prev) > chunk_overlap else prev
                overlapped.append((overlap_text + " " + chunks[i]).strip())
            return overlapped
        
        return chunks

    def _collect_document_chunks(self) -> List[Dict[str, Any]]:
        all_metadata: List[Dict[str, Any]] = []
        files = []
        for ext in ["*.txt", "*.md", "*.json"]:
            files.extend(glob.glob(os.path.join(self.documents_dir, "**", ext), recursive=True))
            files.extend(glob.glob(os.path.join(self.documents_dir, ext)))
        files = list(set(files))

        for file_path in files:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                filename = os.path.basename(file_path)
                chunks = self.chunk_text(content)
                logger.info(f"Ingested {filename}: generated {len(chunks)} chunks.")
                for idx, chunk in enumerate(chunks):
                    all_metadata.append({
                        "source": filename,
                        "chunk_id": idx,
                        "text": chunk
                    })
            except Exception as e:
                logger.error(f"Error reading file {file_path}: {e}")
        return all_metadata

    def ingest_documents(self) -> int:
        """Loads files from documents directory, chunks them, generates embeddings, and saves to index."""
        logger.info("Starting ingestion of documents...")
        all_metadata = self._collect_document_chunks()
        if not all_metadata:
            logger.warning(f"No text, markdown, or JSON files found in {self.documents_dir}")
            return 0

        all_chunks = [m["text"] for m in all_metadata]
        self.metadata_store = all_metadata

        if not self.embedder.available:
            logger.warning(
                "HARD WARNING: Skipping semantic index build because SentenceTransformer is unavailable. "
                "Keyword fallback over documents will be used."
            )
            with open(os.path.join(self.vector_db_dir, "metadata.pkl"), "wb") as f:
                pickle.dump(self.metadata_store, f)
            return len(all_chunks)

        # Create embeddings
        embeddings = self.embedder.encode(all_chunks)
        
        # Normalize for inner product (cosine) similarity
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings_normalized = embeddings / np.where(norms == 0, 1.0, norms)
        
        # Store in FAISS or NumPy
        if FAISS_AVAILABLE:
            self.faiss_index = faiss.IndexFlatIP(self.dimension)
            self.faiss_index.add(embeddings_normalized.astype(np.float32))
            self.metadata_store = all_metadata
            # Save FAISS
            faiss.write_index(self.faiss_index, os.path.join(self.vector_db_dir, "faiss.index"))
            with open(os.path.join(self.vector_db_dir, "metadata.pkl"), "wb") as f:
                pickle.dump(self.metadata_store, f)
        else:
            self.numpy_store = SimpleVectorStore(self.dimension)
            self.numpy_store.add(embeddings_normalized, all_metadata)
            self.numpy_store.save(os.path.join(self.vector_db_dir, "numpy_store.pkl"))

        logger.info(f"Ingestion complete. Total ingested chunks: {len(all_chunks)}")
        return len(all_chunks)

    def load_index(self) -> bool:
        """Loads index from disk. Missing metadata is treated as a failed load."""
        meta_path = os.path.join(self.vector_db_dir, "metadata.pkl")
        if FAISS_AVAILABLE:
            index_path = os.path.join(self.vector_db_dir, "faiss.index")
            if os.path.exists(index_path) and not os.path.exists(meta_path):
                logger.error("FAISS index found but metadata.pkl is missing. Load failed.")
                return False
            if os.path.exists(index_path) and os.path.exists(meta_path):
                try:
                    self.faiss_index = faiss.read_index(index_path)
                    with open(meta_path, "rb") as f:
                        self.metadata_store = pickle.load(f)
                    if not self.metadata_store:
                        logger.error("FAISS metadata is empty. Load failed.")
                        return False
                    logger.info("Successfully loaded FAISS index and metadata.")
                    return True
                except Exception as e:
                    logger.error(f"Failed to load FAISS index: {e}")
                    return False
        else:
            numpy_path = os.path.join(self.vector_db_dir, "numpy_store.pkl")
            if os.path.exists(numpy_path):
                try:
                    self.numpy_store.load(numpy_path)
                    if not self.numpy_store.metadata:
                        logger.error("NumPy store metadata is missing. Load failed.")
                        return False
                    self.metadata_store = self.numpy_store.metadata
                    logger.info("Successfully loaded NumPy-based Vector Store.")
                    return True
                except Exception as e:
                    logger.error(f"Failed to load NumPy store: {e}")
                    return False

        # Keyword-only metadata dump when embeddings were unavailable at ingest time
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "rb") as f:
                    self.metadata_store = pickle.load(f)
                if self.metadata_store:
                    logger.info("Loaded chunk metadata for keyword retrieval.")
                    return True
            except Exception as e:
                logger.error(f"Failed to load metadata.pkl: {e}")
                return False
        return False

    def _keyword_retrieve(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        if not self.metadata_store:
            if not self.load_index():
                self.ingest_documents()
        if not self.metadata_store:
            self.metadata_store = self._collect_document_chunks()
        if not self.metadata_store:
            return []

        tokens = [t for t in query.lower().split() if len(t) > 2]
        scored = []
        for meta in self.metadata_store:
            text = (meta.get("text") or "").lower()
            score = sum(text.count(tok) for tok in tokens)
            scored.append((score, meta))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, meta in scored[:k]:
            results.append({
                "score": float(score),
                "text": meta.get("text", ""),
                "source": meta.get("source", "")
            })
        return results

    def retrieve(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """Given a search query, retrieves top k matching paragraphs/chunks."""
        if not self.embedder.available:
            logger.warning(
                "HARD WARNING: SentenceTransformer unavailable. Using keyword fallback over documents instead of semantic ranking."
            )
            return self._keyword_retrieve(query, k)

        # Ensure index is loaded
        if FAISS_AVAILABLE:
            if self.faiss_index.ntotal == 0 or not self.metadata_store:
                if not self.load_index():
                    # Attempt ingestion if index empty or metadata missing
                    self.ingest_documents()
            
            if self.faiss_index.ntotal == 0 or not self.metadata_store:
                return self._keyword_retrieve(query, k)
                
            query_vector = self.embedder.encode([query])
            norm = np.linalg.norm(query_vector)
            query_vector_normalized = query_vector / (norm if norm > 0 else 1.0)
            
            scores, indices = self.faiss_index.search(query_vector_normalized.astype(np.float32), k)
            
            results = []
            for i, idx in enumerate(indices[0]):
                if idx < 0 or idx >= len(self.metadata_store):
                    continue
                results.append({
                    "score": float(scores[0][i]),
                    "text": self.metadata_store[idx]["text"],
                    "source": self.metadata_store[idx]["source"]
                })
            return results
        else:
            if not self.numpy_store.vectors or not self.metadata_store:
                if not self.load_index():
                    self.ingest_documents()
            
            if not self.numpy_store.vectors:
                return self._keyword_retrieve(query, k)
                
            query_vector = self.embedder.encode([query])[0]
            search_results = self.numpy_store.search(query_vector, k)
            
            results = []
            for res in search_results:
                results.append({
                    "score": res["score"],
                    "text": res["metadata"]["text"],
                    "source": res["metadata"]["source"]
                })
            return results
