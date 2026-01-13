import { useState, useRef, useEffect } from 'react'
import './ChatInterface.css'

const ORCHESTRATOR_URL = import.meta.env.VITE_ORCHESTRATOR_URL || 'http://localhost:8000'

interface Message {
    role: 'user' | 'assistant'
    content: string
    timestamp: Date
}

interface ChatInterfaceProps {
    threadId: string | null
    setThreadId: (id: string) => void
    datasets: any[]
}

export default function ChatInterface({ threadId, setThreadId, datasets }: ChatInterfaceProps) {
    const [messages, setMessages] = useState<Message[]>([])
    const [input, setInput] = useState('')
    const [isLoading, setIsLoading] = useState(false)
    const messagesEndRef = useRef<HTMLDivElement>(null)

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    const sendMessage = async () => {
        if (!input.trim() || isLoading) return

        const userMessage: Message = {
            role: 'user',
            content: input,
            timestamp: new Date()
        }

        setMessages(prev => [...prev, userMessage])
        setInput('')
        setIsLoading(true)

        try {
            const payload: any = {
                message: input,
                uploaded_dataset_ids: datasets.map(d => d.id)
            }

            if (threadId) {
                payload.thread_id = threadId
            }

            const res = await fetch(`${ORCHESTRATOR_URL}/v1/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            })

            if (res.ok) {
                const data = await res.json()

                if (!threadId && data.thread_id) {
                    setThreadId(data.thread_id)
                }

                const assistantMessage: Message = {
                    role: 'assistant',
                    content: data.response || data.message || 'Done.',
                    timestamp: new Date()
                }
                setMessages(prev => [...prev, assistantMessage])
            } else {
                throw new Error('Request failed')
            }
        } catch (err) {
            const errorMessage: Message = {
                role: 'assistant',
                content: 'Sorry, something went wrong. Please try again.',
                timestamp: new Date()
            }
            setMessages(prev => [...prev, errorMessage])
        } finally {
            setIsLoading(false)
        }
    }

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            sendMessage()
        }
    }

    return (
        <div className="chat-container">
            <header className="chat-header glass-card">
                <div className="header-content">
                    <h2>Data Assistant</h2>
                    <span className="status-badge">
                        <span className="status-dot"></span>
                        Ready
                    </span>
                </div>
            </header>

            <div className="messages-container">
                {messages.length === 0 ? (
                    <div className="welcome-screen">
                        <div className="welcome-content">
                            <h2 className="gradient-text">Welcome to Genuity</h2>
                            <p>Your AI-powered data assistant. Upload datasets and ask me anything.</p>

                            <div className="suggestions">
                                <button className="suggestion-chip" onClick={() => setInput('List my datasets')}>
                                    📊 List my datasets
                                </button>
                                <button className="suggestion-chip" onClick={() => setInput('Profile my data')}>
                                    🔍 Profile my data
                                </button>
                                <button className="suggestion-chip" onClick={() => setInput('Generate synthetic data')}>
                                    ✨ Generate synthetic data
                                </button>
                                <button className="suggestion-chip" onClick={() => setInput('Train a model')}>
                                    🤖 Train a model
                                </button>
                            </div>
                        </div>
                    </div>
                ) : (
                    <div className="messages-list">
                        {messages.map((msg, i) => (
                            <div key={i} className={`message ${msg.role} animate-fadeIn`}>
                                <div className="message-avatar">
                                    {msg.role === 'user' ? '👤' : '🤖'}
                                </div>
                                <div className="message-content">
                                    <div className="message-text">{msg.content}</div>
                                    <div className="message-time">
                                        {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                    </div>
                                </div>
                            </div>
                        ))}
                        {isLoading && (
                            <div className="message assistant animate-fadeIn">
                                <div className="message-avatar">🤖</div>
                                <div className="message-content">
                                    <div className="typing-indicator">
                                        <span></span><span></span><span></span>
                                    </div>
                                </div>
                            </div>
                        )}
                        <div ref={messagesEndRef} />
                    </div>
                )}
            </div>

            <div className="input-container">
                <div className="input-wrapper glass-card">
                    <textarea
                        className="chat-input"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder="Ask about your data..."
                        rows={1}
                        disabled={isLoading}
                    />
                    <button
                        className="send-btn btn-primary"
                        onClick={sendMessage}
                        disabled={isLoading || !input.trim()}
                    >
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <line x1="22" y1="2" x2="11" y2="13" />
                            <polygon points="22 2 15 22 11 13 2 9 22 2" />
                        </svg>
                    </button>
                </div>
            </div>
        </div>
    )
}
