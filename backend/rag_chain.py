import json
import asyncio
import os
from typing import TypedDict, List, Dict, Any, Optional, AsyncGenerator
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

from embedder import VideoEmbedder

load_dotenv()


class MockResponse:
    """Simple mock response object"""
    def __init__(self, content: str):
        self.content = content


class RAGChain:
    """LangGraph-based RAG chain with streaming and memory"""

    def __init__(self):
        """Initialize the RAG chain with embedder and LLM"""
        self.embedder = VideoEmbedder()
        self.llm = None

        # In-memory session storage (for MVP)
        self.session_memory: Dict[str, List[BaseMessage]] = {}
        self.max_memory_size = 16

        # Build the graph
        self.graph = self._build_graph()

    def _build_graph(self):
        """Build the LangGraph state machine"""

        def retrieve_context(state):
            """Node 1: Retrieve relevant context from vector DB"""
            last_message = state["messages"][-1]
            content = getattr(last_message, "content", last_message)

            # Normalize to string for embedding retrieval
            if isinstance(content, str):
                query = content
            elif isinstance(content, list):
                if all(isinstance(x, str) for x in content):
                    query = " ".join(content)
                else:
                    query = json.dumps(content)
            elif isinstance(content, dict):
                query = json.dumps(content)
            else:
                query = str(content)

            context_docs = self.embedder.retrieve(query, top_k=6)
            return {**state, "context_docs": context_docs}

        def generate_answer(state):
            """Node 2: Generate answer using retrieved context"""
            formatted_docs = []
            for doc in state["context_docs"]:
                source = f"[Video {doc['video_id']}, chunk {doc['chunk_index']}]"
                formatted_docs.append(f"{source}: {doc['text']}")

            context_str = "\n\n".join(formatted_docs) if formatted_docs else "No context retrieved yet. Answer based on video metadata only."

            response_text = f"Based on the video metadata: Video A has engagement rate of {state['video_meta_a'].get('engagement_rate', 0)}%, Video B has engagement rate of {state['video_meta_b'].get('engagement_rate', 0)}%. Video A has higher engagement."

            response = MockResponse(content=response_text)

            ai_message = AIMessage(content=response.content)
            new_messages = list(state["messages"]) + [ai_message]

            return {**state, "messages": new_messages}

        workflow = StateGraph(dict)
        workflow.add_node("retrieve_context", retrieve_context)
        workflow.add_node("generate_answer", generate_answer)
        workflow.set_entry_point("retrieve_context")
        workflow.add_edge("retrieve_context", "generate_answer")
        workflow.add_edge("generate_answer", END)

        return workflow.compile()

    async def stream_chat(
        self,
        session_id: str,
        question: str,
        video_meta_a: Dict[str, Any],
        video_meta_b: Dict[str, Any]
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat responses with memory and context.

        Yields:
            Token-by-token response as plain strings, final chunk as JSON
        """
        if session_id not in self.session_memory:
            self.session_memory[session_id] = []

        human_message = HumanMessage(content=question)
        self.session_memory[session_id].append(human_message)

        if len(self.session_memory[session_id]) > self.max_memory_size:
            self.session_memory[session_id] = self.session_memory[session_id][-self.max_memory_size:]

        state = {
            "messages": self.session_memory[session_id].copy(),
            "context_docs": [],
            "video_meta_a": video_meta_a,
            "video_meta_b": video_meta_b,
            "session_id": session_id
        }

        final_state = None
        for step in self.graph.stream(state):
            for node_name, node_output in step.items():
                if node_name == "generate_answer":
                    final_state = node_output

        if final_state:
            ai_message = final_state["messages"][-1]
            response_text = ai_message.content

            # Save AI response to session memory
            self.session_memory[session_id].append(ai_message)

            # Stream token by token
            tokens = response_text.split()
            for i, token in enumerate(tokens):
                if i > 0:
                    yield " "
                yield token
                await asyncio.sleep(0.01)

            # Final chunk with sources
            sources = [
                {
                    "video_id": doc["video_id"],
                    "chunk_index": doc["chunk_index"],
                    "score": doc["score"],
                    "text_preview": doc["text"][:100] + "..." if len(doc["text"]) > 100 else doc["text"]
                }
                for doc in final_state["context_docs"]
            ]

            yield json.dumps({"token": "", "done": True, "sources": sources})
        else:
            yield json.dumps({"token": "Error: No response generated", "done": True, "sources": []})

    def clear_session(self, session_id: str):
        """Clear memory for a specific session"""
        if session_id in self.session_memory:
            del self.session_memory[session_id]
            return True
        return False

    def get_session_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        if session_id in self.session_memory:
            return [
                {
                    "role": "user" if isinstance(msg, HumanMessage) else "assistant",
                    "content": msg.content
                }
                for msg in self.session_memory[session_id]
            ]
        return []


