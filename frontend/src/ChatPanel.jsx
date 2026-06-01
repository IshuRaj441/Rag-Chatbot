import React, { useState, useEffect, useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';

const ChatPanel = ({ videoMetaA, videoMetaB }) => {
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [currentStreamToken, setCurrentStreamToken] = useState('');
  const [sessionId, setSessionId] = useState('');
  const messagesEndRef = useRef(null);
  const eventSourceRef = useRef(null);

  // Suggested questions
  const suggestedQuestions = [
    "Why did Video A get more engagement?",
    "Compare the hooks in the first 5 seconds",
    "What's the engagement rate of each?",
    "Who's the creator of Video B?",
    "Suggest improvements for Video B"
  ];

  // Initialize session ID on mount
  useEffect(() => {
    const storedSessionId = localStorage.getItem('rag_session_id');
    if (storedSessionId) {
      setSessionId(storedSessionId);
    } else {
      const newSessionId = uuidv4();
      setSessionId(newSessionId);
      localStorage.setItem('rag_session_id', newSessionId);
    }
  }, []);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    scrollToBottom();
  }, [messages, currentStreamToken]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSendMessage = async () => {
    if (!inputValue.trim() || isStreaming) return;

    const question = inputValue.trim();
    setInputValue('');
    
    // Add user message
    const userMessage = {
      id: uuidv4(),
      role: 'user',
      content: question,
      timestamp: new Date().toISOString()
    };
    setMessages(prev => [...prev, userMessage]);

    // Start streaming
    setIsStreaming(true);
    setCurrentStreamToken('');

    // Prepare metadata for API call
    const videoMetaAJson = JSON.stringify(videoMetaA);
    const videoMetaBJson = JSON.stringify(videoMetaB);

    // Create EventSource for streaming
    const es = new EventSource(
      `/api/chat/stream?session_id=${sessionId}&question=${encodeURIComponent(question)}&video_meta_a=${encodeURIComponent(videoMetaAJson)}&video_meta_b=${encodeURIComponent(videoMetaBJson)}`
    );

    eventSourceRef.current = es;

    let assistantMessageId = uuidv4();
    let fullResponse = '';

    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.done) {
          // Final chunk with sources
          es.close();
          setIsStreaming(false);
          setCurrentStreamToken('');
          
          // Add the complete assistant message
          setMessages(prev => {
            const newMessages = [...prev];
            const assistantIndex = newMessages.findIndex(m => m.id === assistantMessageId);
            
            if (assistantIndex !== -1) {
              newMessages[assistantIndex] = {
                ...newMessages[assistantIndex],
                content: fullResponse,
                sources: data.sources || []
              };
            }
            
            return newMessages;
          });
        } else {
          // Streaming token
          setCurrentStreamToken(prev => prev + data.token);
          fullResponse += data.token;
          
          // Add or update assistant message
          setMessages(prev => {
            const assistantIndex = prev.findIndex(m => m.id === assistantMessageId);
            
            if (assistantIndex === -1) {
              // First token, create new message
              return [
                ...prev,
                {
                  id: assistantMessageId,
                  role: 'assistant',
                  content: fullResponse,
                  isStreaming: true,
                  timestamp: new Date().toISOString()
                }
              ];
            } else {
              // Update existing message
              const newMessages = [...prev];
              newMessages[assistantIndex] = {
                ...newMessages[assistantIndex],
                content: fullResponse
              };
              return newMessages;
            }
          });
        }
      } catch (error) {
        console.error('Error parsing SSE data:', error);
        es.close();
        setIsStreaming(false);
        setCurrentStreamToken('');
        
        // Add error message
        setMessages(prev => [
          ...prev,
          {
            id: uuidv4(),
            role: 'assistant',
            content: 'Sorry, there was an error processing your request.',
            timestamp: new Date().toISOString()
          }
        ]);
      }
    };

    es.onerror = (error) => {
      console.error('EventSource error:', error);
      es.close();
      setIsStreaming(false);
      setCurrentStreamToken('');
      
      setMessages(prev => [
        ...prev,
        {
          id: uuidv4(),
          role: 'assistant',
          content: 'Connection error. Please try again.',
          timestamp: new Date().toISOString()
        }
      ]);
    };
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleSuggestedQuestion = (question) => {
    setInputValue(question);
  };

  const clearChat = () => {
    setMessages([]);
    setCurrentStreamToken('');
    
    // Clear session on server
    fetch(`/api/session/${sessionId}`, { method: 'DELETE' })
      .then(response => {
        if (response.ok) {
          console.log('Session cleared');
        }
      })
      .catch(error => console.error('Error clearing session:', error));
  };

  const formatCitation = (source) => {
    return `[Video ${source.video_id}, chunk ${source.chunk_index}]`;
  };

  return (
    <div className="flex flex-col h-full bg-white rounded-xl shadow-lg border border-gray-200">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex justify-between items-center">
          <h2 className="text-xl font-bold text-gray-900">Analytics Chat</h2>
          <div className="flex items-center space-x-2">
            <span className="text-sm text-gray-600">Session: {sessionId.slice(0, 8)}...</span>
            <button
              onClick={clearChat}
              className="px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
            >
              Clear Chat
            </button>
          </div>
        </div>
        
        {/* Suggested questions */}
        <div className="mt-3 flex flex-wrap gap-2">
          {suggestedQuestions.map((question, index) => (
            <button
              key={index}
              onClick={() => handleSuggestedQuestion(question)}
              disabled={isStreaming}
              className="px-3 py-1.5 text-sm bg-blue-50 text-blue-700 rounded-full hover:bg-blue-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {question}
            </button>
          ))}
        </div>
      </div>

      {/* Messages container */}
      <div className="flex-1 overflow-y-auto p-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-gray-500">
            <div className="text-4xl mb-4">💬</div>
            <p className="text-lg font-medium mb-2">Start a conversation</p>
            <p className="text-sm text-center max-w-md">
              Ask questions about the videos, compare engagement metrics, or get insights about content strategy.
            </p>
            <div className="mt-6 grid grid-cols-1 gap-2">
              {suggestedQuestions.map((question, index) => (
                <button
                  key={index}
                  onClick={() => handleSuggestedQuestion(question)}
                  className="px-4 py-2 text-left bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
                >
                  {question}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[80%] rounded-2xl p-4 ${
                    message.role === 'user'
                      ? 'bg-blue-500 text-white rounded-br-none'
                      : 'bg-gray-100 text-gray-900 rounded-bl-none'
                  }`}
                >
                  <div className="whitespace-pre-wrap">{message.content}</div>
                  
                  {/* Citations */}
                  {message.sources && message.sources.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-200 border-opacity-30">
                      <p className="text-xs font-medium mb-2 opacity-80">Sources:</p>
                      <div className="flex flex-wrap gap-2">
                        {message.sources.map((source, idx) => (
                          <span
                            key={idx}
                            className={`px-2 py-1 text-xs rounded ${
                              source.video_id === 'A'
                                ? 'bg-blue-100 text-blue-800'
                                : 'bg-purple-100 text-purple-800'
                            }`}
                            title={`Score: ${source.score?.toFixed(4) || 'N/A'}\n${source.text_preview}`}
                          >
                            {formatCitation(source)}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {/* Timestamp */}
                  <div className={`text-xs mt-2 ${message.role === 'user' ? 'text-blue-200' : 'text-gray-500'}`}>
                    {new Date(message.timestamp).toLocaleTimeString([], { 
                      hour: '2-digit', 
                      minute: '2-digit' 
                    })}
                  </div>
                </div>
              </div>
            ))}
            
            {/* Streaming indicator */}
            {isStreaming && (
              <div className="flex justify-start">
                <div className="max-w-[80%] rounded-2xl p-4 bg-gray-100 text-gray-900 rounded-bl-none">
                  <div className="whitespace-pre-wrap">
                    {currentStreamToken}
                    <span className="inline-block w-2 h-4 ml-1 bg-gray-400 animate-pulse"></span>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input area */}
      <div className="p-4 border-t border-gray-200">
        <div className="flex space-x-3">
          <div className="flex-1 relative">
            <textarea
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={handleKeyPress}
              placeholder="Ask about the videos... (Press Enter to send, Shift+Enter for newline)"
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
              rows="2"
              disabled={isStreaming}
            />
            <div className="absolute bottom-2 right-2 text-xs text-gray-500">
              {isStreaming ? 'Streaming...' : 'Enter to send'}
            </div>
          </div>
          <button
            onClick={handleSendMessage}
            disabled={!inputValue.trim() || isStreaming}
            className={`px-6 py-3 rounded-xl font-medium transition-colors ${
              !inputValue.trim() || isStreaming
                ? 'bg-gray-200 text-gray-500 cursor-not-allowed'
                : 'bg-blue-500 text-white hover:bg-blue-600'
            }`}
          >
            {isStreaming ? (
              <div className="flex items-center">
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin mr-2"></div>
                Sending...
              </div>
            ) : (
              'Send'
            )}
          </button>
        </div>
        <div className="mt-2 text-xs text-gray-500 text-center">
          Ask about engagement rates, content comparisons, or improvement suggestions
        </div>
      </div>
    </div>
  );
};

export default ChatPanel;