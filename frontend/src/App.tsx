import { useState, useEffect } from 'react'

function App() {
  const [status, setStatus] = useState('Connecting...')

  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then(res => res.json())
      .then(data => setStatus('✅ Backend connected!'))
      .catch(() => setStatus('❌ Backend not available'))
  }, [])

  return (
    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
      <h1>🏥 Local Health Advisor</h1>
      <p>Status: {status}</p>
      <p>Your private wellness dashboard is starting up...</p>
      <div style={{ marginTop: '20px', padding: '15px', backgroundColor: '#f0f0f0', borderRadius: '8px' }}>
        <h3>Next Steps:</h3>
        <ol>
          <li>Make sure the backend is running (python main.py)</li>
          <li>Set up your profile</li>
          <li>Add your Garmin script</li>
          <li>Upload health data</li>
        </ol>
      </div>
    </div>
  )
}

export default App
