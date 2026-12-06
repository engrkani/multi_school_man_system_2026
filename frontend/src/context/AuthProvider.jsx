import { useCallback, useEffect, useMemo, useState } from 'react'

import { AuthContext } from './AuthContext'
import { setAccessToken, setRefreshHandler, setTenantSchoolId } from '../services/apiClient'
import { fetchCurrentUser, login, logoutSession, refreshSession } from '../services/authService'
import { fetchTenantContext } from '../services/tenantService'
import { fetchSchools } from '../services/platformService'

const SELECTED_SCHOOL_KEY = 'edusphere_selected_school_id'

function readStoredSchoolId() {
  try {
    return localStorage.getItem(SELECTED_SCHOOL_KEY)
  } catch {
    return null
  }
}

function writeStoredSchoolId(schoolId) {
  try {
    if (schoolId) {
      localStorage.setItem(SELECTED_SCHOOL_KEY, schoolId)
    } else {
      localStorage.removeItem(SELECTED_SCHOOL_KEY)
    }
  } catch {
    // Ignore storage errors; session still works in-memory.
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [accessToken, setAccessTokenState] = useState(null)
  const [tenantContext, setTenantContext] = useState(null)
  const [selectedSchoolId, setSelectedSchoolIdState] = useState(readStoredSchoolId)
  const [schools, setSchools] = useState([])
  const [isBootstrapping, setIsBootstrapping] = useState(true)
  const [isAuthenticating, setIsAuthenticating] = useState(false)

  const applyAccessToken = useCallback((token) => {
    setAccessTokenState(token)
    setAccessToken(token)
  }, [])

  const applySelectedSchoolId = useCallback((schoolId) => {
    setSelectedSchoolIdState(schoolId)
    setTenantSchoolId(schoolId)
    writeStoredSchoolId(schoolId)
  }, [])

  const clearSessionState = useCallback(() => {
    applyAccessToken(null)
    setUser(null)
    setTenantContext(null)
    setSchools([])
  }, [applyAccessToken])

  const loadTenantContext = useCallback(async (currentUser, schoolId) => {
    if (!currentUser) {
      setTenantContext(null)
      return null
    }
    if (currentUser.must_change_password) {
      setTenantContext(null)
      setTenantSchoolId(null)
      return null
    }

    if (currentUser.role?.scope === 'platform' && schoolId) {
      setTenantSchoolId(schoolId)
    } else {
      setTenantSchoolId(null)
    }

    try {
      const context = await fetchTenantContext()
      setTenantContext(context)
      return context
    } catch (error) {
      const status = error?.response?.status
      if (currentUser.role?.scope === 'platform' && schoolId && [400, 403, 404].includes(status)) {
        applySelectedSchoolId(null)
        const context = await fetchTenantContext()
        setTenantContext(context)
        return context
      }
      throw error
    }
  }, [applySelectedSchoolId])

  const loadSchools = useCallback(async (currentUser) => {
    if (currentUser?.role?.scope !== 'platform' || currentUser?.must_change_password) {
      setSchools([])
      return []
    }

    const data = await fetchSchools({ skipTenantHeader: true })
    setSchools(data)
    return data
  }, [])

  const applyPasswordChangeResult = useCallback(async (result) => {
    applyAccessToken(result.access_token)
    setUser(result.user)
    const schoolId = result.user.role?.scope === 'platform' ? readStoredSchoolId() : null
    if (!schoolId) {
      applySelectedSchoolId(null)
    } else {
      setSelectedSchoolIdState(schoolId)
      setTenantSchoolId(schoolId)
    }
    try {
      await loadTenantContext(result.user, schoolId)
      await loadSchools(result.user)
    } catch {
      return
    }
  }, [applyAccessToken, applySelectedSchoolId, loadSchools, loadTenantContext])

  const refresh = useCallback(async () => {
    try {
      const refreshed = await refreshSession()
      applyAccessToken(refreshed.access_token)
      setUser(refreshed.user)
      const schoolId =
        refreshed.user.role?.scope === 'platform' ? readStoredSchoolId() : null
      await loadTenantContext(refreshed.user, schoolId)
      return refreshed.access_token
    } catch (error) {
      clearSessionState()
      applySelectedSchoolId(null)
      throw error
    }
  }, [applyAccessToken, applySelectedSchoolId, clearSessionState, loadTenantContext])

  useEffect(() => {
    setRefreshHandler(refresh)
    return () => setRefreshHandler(null)
  }, [refresh])

  useEffect(() => {
    let cancelled = false

    async function run() {
      setIsBootstrapping(true)
      try {
        const refreshed = await refreshSession()
        if (cancelled) return
        applyAccessToken(refreshed.access_token)
        setUser(refreshed.user)

        const storedSchoolId =
          refreshed.user.role?.scope === 'platform' ? readStoredSchoolId() : null
        if (storedSchoolId) {
          setSelectedSchoolIdState(storedSchoolId)
        } else {
          applySelectedSchoolId(null)
        }

        await loadTenantContext(refreshed.user, storedSchoolId)
        await loadSchools(refreshed.user)
      } catch {
        if (!cancelled) {
          clearSessionState()
          applySelectedSchoolId(null)
        }
      } finally {
        if (!cancelled) setIsBootstrapping(false)
      }
    }

    run()
    return () => {
      cancelled = true
    }
  }, [applyAccessToken, applySelectedSchoolId, clearSessionState, loadSchools, loadTenantContext])

  const signIn = useCallback(async (credentials) => {
    setIsAuthenticating(true)
    try {
      const result = await login(credentials)
      applyAccessToken(result.access_token)
      setUser(result.user)

      const storedSchoolId =
        result.user.role?.scope === 'platform' ? readStoredSchoolId() : null
      if (result.user.role?.scope !== 'platform') {
        applySelectedSchoolId(null)
      } else if (!storedSchoolId) {
        applySelectedSchoolId(null)
      } else {
        setSelectedSchoolIdState(storedSchoolId)
        setTenantSchoolId(storedSchoolId)
      }

      await loadTenantContext(result.user, result.user.role?.scope === 'platform' ? storedSchoolId : null)
      await loadSchools(result.user)
      return result
    } finally {
      setIsAuthenticating(false)
    }
  }, [applyAccessToken, applySelectedSchoolId, loadSchools, loadTenantContext])

  const signOut = useCallback(async () => {
    try {
      await logoutSession()
    } catch {
      // Always clear local session state even if the server-side logout fails.
    } finally {
      clearSessionState()
      applySelectedSchoolId(null)
    }
  }, [applySelectedSchoolId, clearSessionState])

  const selectSchool = useCallback(async (schoolId) => {
    if (!user || user.role?.scope !== 'platform') {
      return null
    }

    applySelectedSchoolId(schoolId)
    return loadTenantContext(user, schoolId)
  }, [applySelectedSchoolId, loadTenantContext, user])

  const clearSchoolSelection = useCallback(async () => {
    if (!user || user.role?.scope !== 'platform') {
      return null
    }

    applySelectedSchoolId(null)
    return loadTenantContext(user, null)
  }, [applySelectedSchoolId, loadTenantContext, user])

  const reloadCurrentUser = useCallback(async () => {
    const currentUser = await fetchCurrentUser()
    setUser(currentUser)
    return currentUser
  }, [])

  const value = useMemo(() => ({
    user,
    accessToken,
    tenantContext,
    selectedSchoolId,
    schools,
    isAuthenticated: Boolean(user && accessToken),
    isBootstrapping,
    isAuthenticating,
    signIn,
    signOut,
    refresh,
    completePasswordChange: applyPasswordChangeResult,
    selectSchool,
    clearSchoolSelection,
    reloadCurrentUser,
    reloadSchools: () => loadSchools(user),
  }), [
    accessToken,
    applyPasswordChangeResult,
    clearSchoolSelection,
    isAuthenticating,
    isBootstrapping,
    loadSchools,
    refresh,
    reloadCurrentUser,
    schools,
    selectSchool,
    selectedSchoolId,
    signIn,
    signOut,
    tenantContext,
    user,
  ])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
