import { useState } from 'react'
import './App.css'
import ChatInterface from './components/ChatInterface'
import Sidebar from './components/Sidebar'

function App() {
  const [threadId, setThreadId] = useState<string | null>(null)
  const [datasets, setDatasets] = useState<any[]>([])

  return (
    <div className="app-container">
      <Sidebar
        datasets={datasets}
        setDatasets={setDatasets}
        threadId={threadId}
        setThreadId={setThreadId}
      />
      <main className="main-content">
        <ChatInterface
          threadId={threadId}
          setThreadId={setThreadId}
          datasets={datasets}
        />
      </main>
    </div>
  )
}

export default App
