import json
import asyncio
from typing import TypedDict, List, Dict, Any, Optional, AsyncGenerator
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
import os
from dotenv import load_dotenv

from embedder import VideoEmbedder

load_dotenv()


class GraphState(TypedDict):
    """State schema for the LangGraph workflow"""
    messages: List[BaseMessage]
    context_docs: List[Dict[str, Any]]
    video_meta_a: Dict[str, Any]
    video_meta_b: Dict[str, Any]
    session_id: str


class RAGChain:
    """LangGraph-based RAG chain with streaming and memory"""
    
    def __init__(self):
        """Initialize the RAG chain with embedder and LLM"""
        self.embedder = VideoEmbedder()
        self.llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.3,
            streaming=True,
            openai_api_key=os.getenv("OPENAI_API_KEY")
        )
        
        # In-memory session storage (for MVP)
        self.session_memory: Dict[str, List[BaseMessage]] = {}
        self.max_memory_size = 16  # Keep last 16 messages per session
        
        # Build the graph
        self.graph = self._build_graph()
        
    def _build_graph(self):
        """Build the LangGraph state machine"""
        
        def retrieve_context(state: GraphState) -> GraphState:
            """Node 1: Retrieve relevant context from vector DB"""
            # Get the last human message
            last_message = state["messages"][-1]
            query = last_message.content if hasattr(last_message, "content") else str(last_message)
            
            # Retrieve context from both videos (no filter = cross-video)
            context_docs = self.embedder.retrieve(query, top_k=6)
            
            # Update state with retrieved context
            return {**state, "context_docs": context_docs}
        
        def generate_answer(state: GraphState) -> GraphState:
            """Node 2: Generate answer using retrieved context"""
            # Format context documents
            formatted_docs = []
            for doc in state["context_docs"]:
                source = f"[Video {doc['video_id']}, chunk {doc['chunk_index']}]"
                formatted_docs.append(f"{source}: {doc['text']}")
            
            context_str = "\n\n".join(formatted_docs)
            
            # Build system prompt
            system_prompt = f"""You are a social media analytics assistant. You have access to transcripts and metadata for two videos.

Video A metadata: {json.dumps(state['video_meta_a'], indent=2)}
Video B metadata: {json.dumps(state['video_meta_b'], indent=2)}

Retrieved context chunks:
{context_str}

Rules:
- Always cite sources as [Video A, chunk N] or [Video B, chunk N]
- Compute engagement rates dynamically from metadata, never hardcode
- Be concise but specific
- When comparing, use actual numbers from metadata
- If you don't know the answer based on the context, say so
- Focus on insights about content, engagement, and audience response"""
            
            # Get conversation history
            conversation_history = state["messages"][:-1]  # All but the last message
            
            # Prepare messages for LLM
            messages = [
                {"role": "system", "content": system_prompt},
                *[{"role": "user" if isinstance(msg, HumanMessage) else "assistant", 
                   "content": msg.content} for msg in conversation_history],
                {"role": "user", "content": state["messages"][-1].content}
            ]
            
            # Generate response
            response = self.llm.invoke(messages)
            
            # Append AI message to state
            ai_message = AIMessage(content=response.content)
            state["messages"].append(ai_message)
            
            return state
        
        # Build the graph
        workflow = StateGraph(GraphState)
        
        # Add nodes
        workflow.add_node("retrieve_context", retrieve_context)
        workflow.add_node("generate_answer", generate_answer)
        
        # Add edges
        workflow.set_entry_point("retrieve_context")
        workflow.add_edge("retrieve_context", "generate_answer")
        workflow.add_edge("generate_answer", END)
        
        return workflow.compile()
    
    def _format_docs(self, docs: List[Dict[str, Any]]) -> str:
        """Format documents for the prompt"""
        formatted = []
        for doc in docs:
            source = f"[Video {doc['video_id']}, chunk {doc['chunk_index']}]"
            formatted.append(f"{source}: {doc['text']}")
        return "\n\n".join(formatted)
    
    async def stream_chat(self, session_id: str, question: str, 
                         video_meta_a: Dict[str, Any], video_meta_b: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """
        Stream chat responses with memory and context.
        
        Args:
            session_id: Unique session identifier
            question: User's question
            video_meta_a: Metadata for Video A (YouTube)
            video_meta_b: Metadata for Video B (Instagram)
            
        Yields:
            Token-by-token response
        """
        # Initialize or get session memory
        if session_id not in self.session_memory:
            self.session_memory[session_id] = []
        
        # Add new human message
        human_message = HumanMessage(content=question)
        self.session_memory[session_id].append(human_message)
        
        # Limit memory size
        if len(self.session_memory[session_id]) > self.max_memory_size:
            self.session_memory[session_id] = self.session_memory[session_id][-self.max_memory_size:]
        
        # Prepare state
        state = GraphState(
            messages=self.session_memory[session_id].copy(),
            context_docs=[],
            video_meta_a=video_meta_a,
            video_meta_b=video_meta_b,
            session_id=session_id
        )
        
        # Run the graph
        final_state = None
        for step in self.graph.stream(state):
            for node_name, node_output in step.items():
                if node_name == "generate_answer":
                    final_state = node_output
        
        if final_state:
            # Get the AI message that was added
            ai_message = final_state["messages"][-1]
            
            # Stream the response token by token (simulated for now)
            # In a real implementation, we'd hook into the LLM's streaming
            response_text = ai_message.content
            
            # Simulate streaming by yielding tokens
            tokens = response_text.split()
            for i, token in enumerate(tokens):
                # Add space between tokens (except first)
                if i > 0:
                    yield " "
                yield token
                
                # Small delay to simulate streaming
                await asyncio.sleep(0.01)
            
            # Yield final chunk with sources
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
                    "content": msg.content,
                    "timestamp": getattr(msg, "timestamp", None)
                }
                for msg in self.session_memory[session_id]
            ]
        return []


# Test the RAG chain
if __name__ == "__main__":
    async def test_rag():
        # Initialize RAG chain
        rag = RAGChain()
        
        # Test metadata
        test_meta_a = {
            "video_id": "A",
            "title": "YouTube Video About AI",
            "creator": "AI Channel",
            "follower_count": 100000,
            "views": 50000,
            "likes": 2500,
            "comments": 300,
            "engagement_rate": 5.6,
            "upload_date": "2024-01-15",
            "duration_seconds": 300
        }
        
        test_meta_b = {
            "video_id": "B",
            "title": "Instagram Reel About Tech",
            "creator": "Tech Influencer",
            "follower_count": 50000,
            "views": 100000,
            "likes": 8000,
            "comments": 500,
            "engagement_rate": 8.5,
            "upload_date": "2024-01-20",
            "duration_seconds": 60
        }
        
        # Test streaming
        print("Testing RAG chain with streaming...")
        session_id = "test_session_123"
        question = "Compare the engagement rates of these two videos and explain why they might differ."
        
        print(f"Question: {question}")
        print("\nStreaming response:")
        
        async for token in rag.stream_chat(session_id, question, test_meta_a, test_meta_b):
            if token.startswith("{"):
                # This is the final JSON chunk
                data = json.loads(token)
                if data.get("done"):
                    print(f"\n\nSources: {data.get('sources', [])}")
            else:
                print(token, end="", flush=True)
        
        # Test session history
        print(f"\n\nSession history length: {len(rag.get_session_history(session_id))}")
        
        # Test clearing session
        rag.clear_session(session_id)
        print(f"Session cleared. History length: {len(rag.get_session_history(session_id))}")
    
    # Run test
    asyncio.run(test_rag())