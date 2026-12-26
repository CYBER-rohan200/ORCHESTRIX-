"""
RAG (Retrieval-Augmented Generation) Curriculum Agent
Provides personalized curriculum answers based on student's Learning DNA profile
"""

import json
import logging
import os
import pickle
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.embeddings import Embeddings
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from app.agents.learning_dna_agent import generate_learning_dna_profile
from db import supabase

logger = logging.getLogger(__name__)

VECTOR_DIR = Path("vectorstore/curriculum")
VECTOR_DIR.mkdir(parents=True, exist_ok=True)

CURRICULUM_DIR = Path("pdfs/curriculum")
CURRICULUM_DIR.mkdir(parents=True, exist_ok=True)


class GoogleGenAIEmbeddings(Embeddings):
    """LangChain-compatible embeddings wrapper using sentence-transformers (local)."""

    def __init__(self, model: str = "all-MiniLM-L6-v2", api_key: Optional[str] = None):
        """Initialize with a local sentence-transformers model (no API key needed)."""
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(model)
        except ImportError:
            self._model = None
        self._model_name = model

    def _call_api(self, texts: List[str]) -> List[List[float]]:
        if self._model is None:
            return [[0.0] * 384 for _ in texts]
        try:
            embeddings = self._model.encode(texts)
            return [list(emb) for emb in embeddings]
        except Exception as e:
            print(f"Embedding model error: {e}")
            return [[0.0] * 384 for _ in texts]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._call_api(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._call_api([text])[0]


@dataclass
class CurriculumAnswer:
    question: str
    answer: str
    sources: List[Dict[str, Any]]
    personalized_tips: List[str]
    related_topics: List[str]
    difficulty_level: str
    estimated_study_time: str
    confidence: float
    student_id: int
    generated_at: datetime = None

    def __post_init__(self):
        if self.generated_at is None:
            self.generated_at = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["generated_at"] = self.generated_at.isoformat()
        return d


class CurriculumRAGService:
    """RAG service for curriculum questions with Learning DNA personalization."""

    def __init__(self):
        self.embeddings = None
        self.vectorstore = None
        self.llm = None
        self.qa_chain = None
        self._initialized = False
        self._init_models()

    def _init_models(self):
        try:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key or api_key == "your_gemini_api_key_here":
                logger.warning("GEMINI_API_KEY not set, RAG service will use fallback")
                return

            self.embeddings = GoogleGenAIEmbeddings(
                model="all-MiniLM-L6-v2",
                api_key=None
            )

            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                google_api_key=api_key,
                temperature=0.3,
                max_output_tokens=2048
            )

            self._load_or_create_vectorstore()
            self._initialized = True
            logger.info("RAG service initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize RAG service: {e}")

    def _load_or_create_vectorstore(self):
        index_path = VECTOR_DIR / "faiss_index"

        if index_path.exists():
            try:
                self.vectorstore = FAISS.load_local(
                    str(index_path),
                    self.embeddings,
                    allow_dangerous_deserialization=True
                )
                logger.info("Loaded existing curriculum vectorstore")
                return
            except Exception as e:
                logger.warning(f"Failed to load vectorstore: {e}")

        self._create_vectorstore()

    def _create_vectorstore(self):
        documents = self._load_curriculum_documents()

        if not documents:
            logger.warning("No curriculum documents found, creating empty vectorstore")
            placeholder = Document(page_content="Curriculum content not yet loaded. Please add PDFs to pdfs/curriculum/", metadata={"source": "placeholder"})
            self.vectorstore = FAISS.from_documents([placeholder], self.embeddings)
            return

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

        chunks = text_splitter.split_documents(documents)
        logger.info(f"Created {len(chunks)} chunks from {len(documents)} documents")

        self.vectorstore = FAISS.from_documents(chunks, self.embeddings)
        self.vectorstore.save_local(str(VECTOR_DIR / "faiss_index"))
        logger.info("Curriculum vectorstore created and saved")

    def _load_curriculum_documents(self) -> List[Document]:
        documents = []

        for pdf_path in CURRICULUM_DIR.glob("*.pdf"):
            try:
                import fitz
                doc = fitz.open(pdf_path)
                for page_num, page in enumerate(doc):
                    text = page.get_text()
                    if text.strip():
                        documents.append(Document(
                            page_content=text,
                            metadata={"source": pdf_path.name, "page": page_num + 1, "type": "pdf"}
                        ))
                doc.close()
                logger.info(f"Loaded PDF: {pdf_path.name} ({len(doc)} pages)")
            except Exception as e:
                logger.warning(f"Failed to load PDF {pdf_path}: {e}")

        for txt_path in CURRICULUM_DIR.glob("*.txt"):
            try:
                content = txt_path.read_text(encoding="utf-8")
                if content.strip():
                    documents.append(Document(page_content=content, metadata={"source": txt_path.name, "type": "text"}))
            except Exception as e:
                logger.warning(f"Failed to load text file {txt_path}: {e}")

        for md_path in CURRICULUM_DIR.glob("*.md"):
            try:
                content = md_path.read_text(encoding="utf-8")
                if content.strip():
                    documents.append(Document(page_content=content, metadata={"source": md_path.name, "type": "markdown"}))
            except Exception as e:
                logger.warning(f"Failed to load markdown {md_path}: {e}")

        return documents

    def add_curriculum_document(self, file_path: str, content: Optional[str] = None) -> bool:
        try:
            if not self.vectorstore:
                self._create_vectorstore()

            if content:
                doc = Document(page_content=content, metadata={"source": file_path, "type": "manual"})
            else:
                path = Path(file_path)
                if path.suffix == ".pdf":
                    import fitz
                    doc = fitz.open(path)
                    full_text = ""
                    for page in doc:
                        full_text += page.get_text()
                    doc.close()
                    doc = Document(page_content=full_text, metadata={"source": path.name, "type": "pdf"})
                else:
                    content = path.read_text(encoding="utf-8")
                    doc = Document(page_content=content, metadata={"source": path.name, "type": "text"})

            text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
            chunks = text_splitter.split_documents([doc])
            self.vectorstore.add_documents(chunks)
            self.vectorstore.save_local(str(VECTOR_DIR / "faiss_index"))
            logger.info(f"Added {len(chunks)} chunks from {file_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to add curriculum document: {e}")
            return False

    def _get_student_profile(self, student_id: int) -> Optional[Dict[str, Any]]:
        try:
            response = supabase.table("learning_profiles").select("*").eq("student_id", student_id).order("created_at", desc=True).limit(1).execute()
            if response.data:
                return response.data[0]
        except Exception as e:
            logger.error(f"Error fetching student profile: {e}")
        return None

    def _build_personalized_prompt(self, question: str, profile: Dict[str, Any]) -> str:
        archetype = profile.get("learning_archetype", "balanced-adaptive")
        strengths = profile.get("strengths", [])
        growth_areas = profile.get("growth_areas", [])
        recommendations = profile.get("subject_recommendations", [])

        archetype_guides = {
            "Innovator": "Use creative analogies, design thinking approaches, and real-world applications. Encourage experimentation.",
            "Analytical Explorer": "Provide structured breakdowns, logical frameworks, and data-driven explanations. Use step-by-step reasoning.",
            "Creative Builder": "Focus on hands-on projects, visual models, and building things. Use maker-style explanations.",
            "Strategic Thinker": "Emphasize frameworks, decision trees, and strategic approaches. Connect concepts to bigger picture.",
            "Systems Solver": "Show interconnectedness, system diagrams, and holistic views. Explain how parts relate to whole.",
            "balanced-adaptive": "Use balanced mix of visual, logical, and practical approaches. Adapt based on topic.",
            "analytical-structured": "Provide clear structure, outlines, and systematic breakdowns.",
            "expressive-collaborative": "Use discussion-based explanations, group learning analogies, and communication-focused approaches.",
            "applied-practical": "Focus on practical applications, real-world problems, and hands-on practice."
        }

        guide = archetype_guides.get(archetype, archetype_guides["balanced-adaptive"])

        return f"""
You are an expert tutor helping a student with their curriculum questions.

STUDENT PROFILE:
- Learning Archetype: {archetype}
- Strengths: {', '.join(strengths) if strengths else 'Not specified'}
- Growth Areas: {', '.join(growth_areas) if growth_areas else 'Not specified'}
- Recommended Subjects: {', '.join(recommendations) if recommendations else 'Not specified'}

PERSONALIZATION GUIDE: {guide}

INSTRUCTIONS:
1. Answer the question clearly and accurately based on the curriculum content
2. Adapt your explanation style to the student's learning archetype
3. Provide 2-3 personalized study tips based on their profile
4. Suggest 2-3 related topics they should explore next
5. Indicate difficulty level and estimated study time
6. Cite sources from the curriculum

QUESTION: {question}

FORMAT YOUR RESPONSE AS JSON:
{{
    "answer": "Your detailed answer here...",
    "personalized_tips": ["Tip 1", "Tip 2", "Tip 3"],
    "related_topics": ["Topic 1", "Topic 2", "Topic 3"],
    "difficulty_level": "beginner|intermediate|advanced",
    "estimated_study_time": "X minutes",
    "confidence": 0.85
}}
"""

    def answer_question(self, student_id: int, question: str) -> CurriculumAnswer:
        if not self._initialized:
            return self._fallback_answer(student_id, question)

        try:
            profile = self._get_student_profile(student_id) or {}

            retriever = self.vectorstore.as_retriever(search_kwargs={"k": 5})
            docs = retriever.get_relevant_documents(question)

            context = "\n\n".join([f"[Source: {d.metadata.get('source', 'unknown')}] {d.page_content}" for d in docs])

            prompt = self._build_personalized_prompt(question, profile)
            full_prompt = f"{prompt}\n\nCURRICULUM CONTEXT:\n{context}\n\nAnswer the question using the context above."

            response = self.llm.invoke(full_prompt)
            answer_text = response.content

            import re
            json_match = re.search(r'\{.*\}', answer_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
            else:
                parsed = {
                    "answer": answer_text,
                    "personalized_tips": [],
                    "related_topics": [],
                    "difficulty_level": "intermediate",
                    "estimated_study_time": "30 minutes",
                    "confidence": 0.7
                }

            sources = []
            for d in docs:
                sources.append({
                    "source": d.metadata.get("source", "unknown"),
                    "page": d.metadata.get("page"),
                    "type": d.metadata.get("type", "unknown"),
                    "preview": d.page_content[:200] + "..."
                })

            return CurriculumAnswer(
                question=question,
                answer=parsed.get("answer", "Unable to generate answer"),
                sources=sources,
                personalized_tips=parsed.get("personalized_tips", []),
                related_topics=parsed.get("related_topics", []),
                difficulty_level=parsed.get("difficulty_level", "intermediate"),
                estimated_study_time=parsed.get("estimated_study_time", "30 minutes"),
                confidence=parsed.get("confidence", 0.7),
                student_id=student_id
            )

        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return self._fallback_answer(student_id, question)

    def _fallback_answer(self, student_id: int, question: str) -> CurriculumAnswer:
        return CurriculumAnswer(
            question=question,
            answer=f"I'm unable to access the curriculum database right now. For your question about '{question}', I recommend checking your textbook or asking your teacher directly.",
            sources=[],
            personalized_tips=["Check your class notes and textbook", "Ask your teacher for clarification", "Form a study group with peers"],
            related_topics=[],
            difficulty_level="unknown",
            estimated_study_time="N/A",
            confidence=0.1,
            student_id=student_id
        )

    def get_curriculum_stats(self) -> Dict[str, Any]:
        if not self.vectorstore:
            return {"status": "not_initialized", "documents": 0, "chunks": 0}

        try:
            return {
                "status": "ready",
                "index_path": str(VECTOR_DIR / "faiss_index"),
                "embedding_model": "text-embedding-004",
                "llm_model": "gemini-2.5-flash"
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}


curriculum_rag_service = CurriculumRAGService()
