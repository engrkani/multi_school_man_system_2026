import { useCallback, useEffect, useMemo, useState } from 'react'

import { SystemHealthContext } from './SystemHealthContext'
import { fetchDatabaseHealth, fetchHealth } from '../services/healthService'
import { getApiErrorMessage } from '../utils/apiError'

const REFRESH_INTERVAL_MS = 60000

function toCheckResult(result, fallbackMessage) {
  if (result.status === 'fulfilled') {
    return {
      status: 'online',
      data: result.value,
      error: null,
    }
  }

  return {
    status: 'offline',
    data: null,
    error: getApiErrorMessage(result.reason, fallbackMessage),
  }
}

export function SystemHealthProvider({ children }) {
  const [snapshot, setSnapshot] = useState({
    api: null,
    database: null,
    isRefreshing: false,
    lastCheckedAt: null,
  })

  const refresh = useCallback(async () => {
    setSnapshot((current) => ({ ...current, isRefreshing: true }))

    const [apiResult, databaseResult] = await Promise.allSettled([
      fetchHealth(),
      fetchDatabaseHealth(),
    ])

    setSnapshot({
      api: toCheckResult(apiResult, 'The API did not respond.'),
      database: toCheckResult(databaseResult, 'The database did not respond.'),
      isRefreshing: false,
      lastCheckedAt: new Date().toISOString(),
    })
  }, [])

  useEffect(() => {
    const initialCheckId = window.setTimeout(refresh, 0)
    const intervalId = window.setInterval(refresh, REFRESH_INTERVAL_MS)

    return () => {
      window.clearTimeout(initialCheckId)
      window.clearInterval(intervalId)
    }
  }, [refresh])

  const value = useMemo(
    () => ({
      ...snapshot,
      refresh,
    }),
    [snapshot, refresh],
  )

  return <SystemHealthContext.Provider value={value}>{children}</SystemHealthContext.Provider>
}
