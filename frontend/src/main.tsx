import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { initHighContrast } from './utils/highContrast'
import './index.css'

initHighContrast()

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
