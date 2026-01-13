import { useEffect, useRef } from 'react'
import './Sidebar.css'

const ORCHESTRATOR_URL = import.meta.env.VITE_ORCHESTRATOR_URL || 'http://localhost:8000'
const CATALOG_URL = import.meta.env.VITE_CATALOG_URL || 'http://localhost:8008'

interface SidebarProps {
    datasets: any[]
    setDatasets: (datasets: any[]) => void
    threadId: string | null
    setThreadId: (id: string | null) => void
}

export default function Sidebar({ datasets, setDatasets, threadId, setThreadId }: SidebarProps) {
    const fileInputRef = useRef<HTMLInputElement>(null)

    useEffect(() => {
        fetchDatasets()
    }, [])

    const fetchDatasets = async () => {
        try {
            const res = await fetch(`${CATALOG_URL}/v1/datasets`)
            if (res.ok) {
                const data = await res.json()
                setDatasets(data)
            }
        } catch (err) {
            console.error('Failed to fetch datasets:', err)
        }
    }

    const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0]
        if (!file) return

        const formData = new FormData()
        formData.append('file', file)
        formData.append('name', file.name.replace(/\.[^/.]+$/, ''))

        try {
            const res = await fetch(`${ORCHESTRATOR_URL}/v1/upload`, {
                method: 'POST',
                body: formData
            })

            if (res.ok) {
                await fetchDatasets()
            }
        } catch (err) {
            console.error('Upload failed:', err)
        }
    }

    const startNewChat = () => {
        setThreadId(null)
    }

    return (
        <aside className="sidebar glass-card">
            <div className="sidebar-header">
                <h1 className="logo">
                    <span className="gradient-text">Genuity</span>
                    <span className="logo-subtitle">Data Copilot</span>
                </h1>
            </div>

            <button className="btn btn-primary new-chat-btn" onClick={startNewChat}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M12 5v14M5 12h14" />
                </svg>
                New Chat
            </button>

            <div className="sidebar-section">
                <h3 className="section-title">Your Datasets</h3>
                <div className="datasets-list">
                    {datasets.length === 0 ? (
                        <p className="empty-state">No datasets yet</p>
                    ) : (
                        datasets.map((ds) => (
                            <div key={ds.id} className="dataset-item">
                                <div className="dataset-icon">📊</div>
                                <div className="dataset-info">
                                    <span className="dataset-name">{ds.name}</span>
                                    <span className="dataset-meta">{ds.row_count} rows</span>
                                </div>
                            </div>
                        ))
                    )}
                </div>
            </div>

            <div className="sidebar-footer">
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileUpload}
                    accept=".csv,.parquet,.xlsx"
                    style={{ display: 'none' }}
                />
                <button
                    className="btn btn-secondary upload-btn"
                    onClick={() => fileInputRef.current?.click()}
                >
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                        <polyline points="17 8 12 3 7 8" />
                        <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                    Upload Dataset
                </button>
            </div>
        </aside>
    )
}
