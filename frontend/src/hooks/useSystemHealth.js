import { useContext } from 'react'

import { SystemHealthContext } from '../context/SystemHealthContext'

export function useSystemHealth() {
  const context = useContext(SystemHealthContext)

  if (!context) {
    throw new Error('useSystemHealth must be used within a SystemHealthProvider.')
  }

  return context
}
