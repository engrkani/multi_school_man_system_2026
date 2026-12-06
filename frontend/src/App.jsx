import { BrowserRouter } from 'react-router-dom'

import { AuthProvider } from './context/AuthProvider'
import { SystemHealthProvider } from './context/SystemHealthProvider'
import { AppRoutes } from './routes/AppRoutes'

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <SystemHealthProvider>
          <AppRoutes />
        </SystemHealthProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
