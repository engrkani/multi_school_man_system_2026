import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import {
  Building2,
  CheckCircle2,
  KeyRound,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  Shield,
  UserPlus,
  Users,
} from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import {
  activateSchool,
  activateSchoolSubscription,
  createInitialSchoolAdmin,
  createSchool,
  fetchPlatformUsers,
  fetchSchools,
  getSchoolSubscription,
  reactivateSchool,
  renewSchoolSubscription,
  resetUserPassword,
  suspendSchool,
  updateSchool,
  updateSchoolSubscription,
} from '../services/platformService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const schoolTypes = [
  { value: 'junior_secondary', label: 'Junior secondary' },
  { value: 'senior_secondary', label: 'Senior secondary' },
  { value: 'combined_secondary', label: 'Combined secondary' },
]

const statusVariants = {
  pending: 'warning',
  active: 'success',
  suspended: 'danger',
}

function formatStatus(status) {
  return status ? status.replaceAll('_', ' ') : 'unknown'
}

function formatSchoolType(type) {
  return type ? type.replaceAll('_', ' ') : '—'
}

function createIdempotencyKey() {
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID()
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}


const emptyCreateForm = {
  name: '',
  code: '',
  motto: '',
  address: '',
  state: '',
  lga: '',
  email: '',
  phone: '',
  principal_name: '',
  school_type: 'combined_secondary',
}

const emptyAdminForm = {
  email: '',
  password: '',
  first_name: '',
  last_name: '',
  phone: '',
}

const emptyResetForm = {
  temporary_password: '',
  confirm_temporary_password: '',
}

function toOptional(value) {
  const trimmed = typeof value === 'string' ? value.trim() : value
  return trimmed ? trimmed : null
}

function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}

function toEditForm(school) {
  return {
    name: school?.name || '',
    motto: school?.motto || '',
    address: school?.address || '',
    state: school?.state || '',
    lga: school?.lga || '',
    email: school?.email || '',
    phone: school?.phone || '',
    principal_name: school?.principal_name || '',
    school_type: school?.school_type || 'combined_secondary',
  }
}

function Field({ label, htmlFor, children, hint }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  )
}

function Input(props) {
  return (
    <input
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50',
        props.className,
      )}
    />
  )
}

function Select(props) {
  return (
    <select
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-200',
        props.className,
      )}
    />
  )
}

export function SchoolsPage() {
  const {
    user,
    tenantContext,
    selectedSchoolId,
    selectSchool,
    clearSchoolSelection,
    reloadSchools,
  } = useAuth()
  const isPlatformUser = user?.role?.scope === 'platform'

  const [schools, setSchools] = useState([])
  const [users, setUsers] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [schoolSearch, setSchoolSearch] = useState('')
  const [schoolSort, setSchoolSort] = useState('name_asc')
  const [selectedId, setSelectedId] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [usersLoading, setUsersLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [usersError, setUsersError] = useState('')
  const [busyAction, setBusyAction] = useState('')
  const [actionMessage, setActionMessage] = useState('')
  const [actionError, setActionError] = useState('')

  const [createForm, setCreateForm] = useState(emptyCreateForm)
  const [editForm, setEditForm] = useState(null)
  const [adminForm, setAdminForm] = useState(emptyAdminForm)
  const [subscription, setSubscription] = useState(null)
  const [subscriptionLoading, setSubscriptionLoading] = useState(false)
  const [subscriptionActionMessage, setSubscriptionActionMessage] = useState('')
  const [subscriptionActionError, setSubscriptionActionError] = useState('')
  const [subscriptionForm, setSubscriptionForm] = useState({
    plan_name: '',
    duration_days: 365,
    max_active_students: 0,
    max_active_teachers: 0,
    max_active_form_master_assignments: 0,
  })
  const [resetTargetId, setResetTargetId] = useState(null)
  const [resetForm, setResetForm] = useState(emptyResetForm)
  const [userActionMessage, setUserActionMessage] = useState('')
  const [userActionError, setUserActionError] = useState('')
  const [userSearch, setUserSearch] = useState('')
  const [userRoleFilter, setUserRoleFilter] = useState('')
  const [userStatusFilter, setUserStatusFilter] = useState('')
  const [userSchoolFilter, setUserSchoolFilter] = useState('')
  const [userSort, setUserSort] = useState('name_asc')
  const selectedIdRef = useRef(null)
  const subscriptionActionInFlightRef = useRef(false)
  const subscriptionRequestRef = useRef({ key: '', fingerprint: '' })

  useEffect(() => {
    selectedIdRef.current = selectedId
  }, [selectedId])

  useEffect(() => {
    subscriptionRequestRef.current = { key: '', fingerprint: '' }
  }, [subscriptionForm])

  const selectedSchool = useMemo(
    () => schools.find((school) => school.id === selectedId) || null,
    [schools, selectedId],
  )

  const filteredSchools = useMemo(() => {
    const q = schoolSearch.trim().toLowerCase()
    const filtered = schools.filter((s) => {
      const name = String(s.name || '').toLowerCase()
      const code = String(s.code || '').toLowerCase()
      const matchesSearch = !q || name.includes(q) || code.includes(q)
      const matchesStatus = !statusFilter || s.status === statusFilter
      return matchesSearch && matchesStatus
    })
    return [...filtered].sort((a, b) => {
      if (schoolSort === 'created_desc') return String(b.created_at || '').localeCompare(String(a.created_at || ''))
      if (schoolSort === 'created_asc') return String(a.created_at || '').localeCompare(String(b.created_at || ''))
      if (schoolSort === 'name_desc') return String(b.name || '').localeCompare(String(a.name || ''))
      return String(a.name || '').localeCompare(String(b.name || ''))
    })
  }, [schools, schoolSearch, statusFilter, schoolSort])

  const filteredUsers = useMemo(() => {
    const query = userSearch.trim().toLowerCase()
    const filtered = users.filter((u) => {
      const name = (u.full_name || `${u.first_name || ''} ${u.last_name || ''}`).toLowerCase()
      const email = (u.email || '').toLowerCase()
      const matchesSearch = !query || name.includes(query) || email.includes(query)
      const matchesRole = !userRoleFilter || u.role?.code === userRoleFilter
      const matchesStatus = !userStatusFilter || (userStatusFilter === 'active' ? u.is_active : !u.is_active)
      const schoolName = u.school?.name || ''
      const matchesSchool = !userSchoolFilter || schoolName === userSchoolFilter
      return matchesSearch && matchesRole && matchesStatus && matchesSchool
    })
    return [...filtered].sort((a, b) => {
      if (userSort === 'created_desc') return String(b.created_at || '').localeCompare(String(a.created_at || ''))
      if (userSort === 'created_asc') return String(a.created_at || '').localeCompare(String(b.created_at || ''))
      const an = (a.full_name || `${a.first_name || ''} ${a.last_name || ''}`).toLowerCase()
      const bn = (b.full_name || `${b.first_name || ''} ${b.last_name || ''}`).toLowerCase()
      if (userSort === 'name_desc') return bn.localeCompare(an)
      return an.localeCompare(bn)
    })
  }, [users, userSearch, userRoleFilter, userStatusFilter, userSchoolFilter, userSort])

  const userRoleOptions = useMemo(() => [...new Set(users.map((u) => u.role?.code).filter(Boolean))], [users])
  const userSchoolOptions = useMemo(() => [...new Set(users.map((u) => u.school?.name).filter(Boolean))].sort(), [users])
  const hasSchoolControls = Boolean(schoolSearch.trim() || statusFilter || schoolSort !== 'name_asc')
  const hasUserControls = Boolean(userSearch.trim() || userRoleFilter || userStatusFilter || userSchoolFilter || userSort !== 'name_asc')

  const loadSchoolList = useCallback(async (filter = '', preferredId = null) => {
    setIsLoading(true)
    setLoadError('')
    try {
      const data = await fetchSchools(filter ? { params: { status: filter } } : {})
      setSchools(data)
      const current = selectedIdRef.current
      const nextId =
        (preferredId && data.some((school) => school.id === preferredId) && preferredId) ||
        (data.some((school) => school.id === current) ? current : data[0]?.id ?? null)
      setSelectedId(nextId)
      const nextSchool = data.find((school) => school.id === nextId) || null
      setEditForm(nextSchool ? toEditForm(nextSchool) : null)
      return data
    } catch (error) {
      setLoadError(getApiErrorMessage(error, 'Unable to load schools.'))
      setSchools([])
      setSelectedId(null)
      setEditForm(null)
      return []
    } finally {
      setIsLoading(false)
    }
  }, [])

  const loadUserList = useCallback(async () => {
    setUsersLoading(true)
    setUsersError('')
    try {
      const data = await fetchPlatformUsers()
      setUsers(data)
      return data
    } catch (error) {
      setUsersError(getApiErrorMessage(error, 'Unable to load users.'))
      setUsers([])
      return []
    } finally {
      setUsersLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!isPlatformUser) return undefined
    const timer = setTimeout(() => {
      void loadSchoolList(statusFilter)
      void loadUserList()
    }, 0)
    return () => clearTimeout(timer)
  }, [isPlatformUser, loadSchoolList, loadUserList, statusFilter])


  function selectSchoolRow(school) {
    setSelectedId(school.id)
    setEditForm(toEditForm(school))
    setAdminForm(emptyAdminForm)
    setSubscription(null)
    setSubscriptionActionMessage('')
    setSubscriptionActionError('')
    setActionMessage('')
    setActionError('')
    if (selectedSchoolId !== school.id && selectSchool) {
      void Promise.resolve(selectSchool(school.id)).catch(() => {})
    }
    void loadSchoolSubscription(school.id)
  }

  async function loadSchoolSubscription(schoolId) {
    setSubscriptionLoading(true)
    try {
      const sub = await getSchoolSubscription(schoolId)
      setSubscription(sub)
      setSubscriptionForm({
        plan_name: sub?.plan_name || '',
        duration_days: sub?.duration_days || 365,
        max_active_students: sub?.max_active_students ?? 0,
        max_active_teachers: sub?.max_active_teachers ?? 0,
        max_active_form_master_assignments: sub?.max_active_form_master_assignments ?? 0,
      })
    } catch (error) {
      setSubscription(null)
      setSubscriptionForm({
        plan_name: '',
        duration_days: 365,
        max_active_students: 0,
        max_active_teachers: 0,
        max_active_form_master_assignments: 0,
      })
      setActionError(getApiErrorMessage(error, 'Unable to load subscription.'))
    } finally {
      setSubscriptionLoading(false)
    }
  }

  async function refreshAll(preferredId = selectedId) {
    await Promise.all([loadSchoolList(statusFilter, preferredId), loadUserList()])
    if (reloadSchools) await reloadSchools()
  }

  async function handleCreateSchool(event) {
    event.preventDefault()
    setBusyAction('create')
    setActionError('')
    setActionMessage('')
    try {
      const payload = {
        name: createForm.name.trim(),
        code: createForm.code.trim().toUpperCase(),
        motto: toOptional(createForm.motto),
        address: toOptional(createForm.address),
        state: toOptional(createForm.state),
        lga: toOptional(createForm.lga),
        email: toOptional(createForm.email),
        phone: toOptional(createForm.phone),
        principal_name: toOptional(createForm.principal_name),
        school_type: createForm.school_type,
      }
      const created = await createSchool(payload)
      setCreateForm(emptyCreateForm)
      setActionMessage(`School "${created.name}" created.`)
      await refreshAll(created.id)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to create school.'))
    } finally {
      setBusyAction('')
    }
  }

  async function handleUpdateSchool(event) {
    event.preventDefault()
    if (!selectedSchool || !editForm) return
    setBusyAction('update')
    setActionError('')
    setActionMessage('')
    try {
      const payload = {
        name: editForm.name.trim(),
        motto: toOptional(editForm.motto),
        address: toOptional(editForm.address),
        state: toOptional(editForm.state),
        lga: toOptional(editForm.lga),
        email: toOptional(editForm.email),
        phone: toOptional(editForm.phone),
        principal_name: toOptional(editForm.principal_name),
        school_type: editForm.school_type,
      }
      const updated = await updateSchool(selectedSchool.id, payload)
      setActionMessage(`School "${updated.name}" updated.`)
      await refreshAll(updated.id)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to update school.'))
    } finally {
      setBusyAction('')
    }
  }

  async function handleStatusAction(action) {
    if (!selectedSchool) return
    setBusyAction(action)
    setActionError('')
    setActionMessage('')
    try {
      let updated
      if (action === 'activate') updated = await activateSchool(selectedSchool.id)
      if (action === 'suspend') updated = await suspendSchool(selectedSchool.id)
      if (action === 'reactivate') updated = await reactivateSchool(selectedSchool.id)
      setActionMessage(`School status changed to ${updated.status}.`)
      await refreshAll(updated.id)
      if (selectedSchoolId === updated.id) {
        await selectSchool(updated.id)
      }
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to change school status.'))
    } finally {
      setBusyAction('')
    }
  }

  async function handleCreateAdmin(event) {
    event.preventDefault()
    if (!selectedSchool) return
    setBusyAction('admin')
    setActionError('')
    setActionMessage('')
    try {
      const payload = {
        email: adminForm.email.trim().toLowerCase(),
        password: adminForm.password,
        first_name: adminForm.first_name.trim(),
        last_name: adminForm.last_name.trim(),
        phone: toOptional(adminForm.phone),
      }
      const created = await createInitialSchoolAdmin(selectedSchool.id, payload)
      setAdminForm(emptyAdminForm)
      setActionMessage(`Initial school administrator created for ${created.email}.`)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to create initial administrator.'))
    } finally {
      setBusyAction('')
    }
  }

  async function handleTenantSelect(schoolId) {
    setActionError('')
    try {
      if (!schoolId) {
        await clearSchoolSelection()
      } else {
        await selectSchool(schoolId)
      }
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to change tenant context.'))
    }
  }

  function openResetForm(userId) {
    setResetTargetId(userId)
    setResetForm(emptyResetForm)
    setUserActionError('')
    setUserActionMessage('')
  }

  function closeResetForm() {
    setResetTargetId(null)
    setResetForm(emptyResetForm)
  }

  async function handleResetUserPassword(event, targetUser) {
    event.preventDefault()
    setUserActionError('')
    setUserActionMessage('')
    if (resetForm.temporary_password !== resetForm.confirm_temporary_password) {
      setUserActionError('Temporary password and confirmation do not match.')
      return
    }
    if (resetForm.temporary_password.length < 12) {
      setUserActionError('Temporary password must be at least 12 characters.')
      return
    }
    setBusyAction(`reset:${targetUser.id}`)
    try {
      await resetUserPassword(targetUser.id, {
        temporary_password: resetForm.temporary_password,
        confirm_temporary_password: resetForm.confirm_temporary_password,
      })
      closeResetForm()
      setUserActionMessage(
        `Password reset for ${targetUser.email}. The user must change it at next sign-in.`,
      )
      await loadUserList()
    } catch (error) {
      setUserActionError(getApiErrorMessage(error, 'Unable to reset user password.'))
    } finally {
      setBusyAction('')
    }
  }

  async function handleSubscriptionAction(requestedAction) {
    if (!selectedSchool || subscriptionActionInFlightRef.current) return
    const schoolId = selectedSchool.id
    const action =
      requestedAction === 'combined'
        ? subscription?.provisioning_state === 'configured'
          ? 'update'
          : 'activate'
        : requestedAction
    const payload = {
      plan_name: subscriptionForm.plan_name.trim(),
      duration_days: Number(subscriptionForm.duration_days),
      max_active_students: Number(subscriptionForm.max_active_students),
      max_active_teachers: Number(subscriptionForm.max_active_teachers),
      max_active_form_master_assignments: Number(subscriptionForm.max_active_form_master_assignments),
    }
    if (!payload.plan_name) {
      setSubscriptionActionError('Plan name is required.')
      return
    }
    if (subscriptionForm.duration_days === '' || !Number.isInteger(payload.duration_days) || payload.duration_days < 1 || payload.duration_days > 3650) {
      setSubscriptionActionError('Duration must be between 1 and 3650 days.')
      return
    }
    for (const [key, label] of [['max_active_students', 'Max active students'], ['max_active_teachers', 'Max active teachers'], ['max_active_form_master_assignments', 'Max form-master assignments']]) {
      if (subscriptionForm[key] === '' || !Number.isInteger(payload[key]) || payload[key] < 0) {
        setSubscriptionActionError(`${label} must be 0 or greater.`)
        return
      }
    }

    const fingerprint = JSON.stringify(payload)
    if (!subscriptionRequestRef.current.key || subscriptionRequestRef.current.fingerprint !== fingerprint) {
      subscriptionRequestRef.current = { key: createIdempotencyKey(), fingerprint }
    }
    const config = { headers: { 'Idempotency-Key': subscriptionRequestRef.current.key } }
    subscriptionActionInFlightRef.current = true
    setBusyAction(`subscription-${action}`)
    setSubscriptionActionError('')
    setSubscriptionActionMessage('')
    setActionError('')
    setActionMessage('')
    try {
      let result
      let refreshed = false
      if (action === 'activate' || action === 'update') {
        const call = action === 'activate' ? activateSchoolSubscription : updateSchoolSubscription
        try {
          result = await call(schoolId, payload, config)
        } catch (error) {
          const message = getApiErrorMessage(error, 'Could not update subscription.')
          if (action !== 'activate' || error?.response?.status !== 409 || !/already activated/i.test(message)) throw error
          const saved = await getSchoolSubscription(schoolId)
          if (saved?.status !== 'active') throw error
          result = saved
          refreshed = true
        }
      } else {
        result = await renewSchoolSubscription(schoolId, payload, config)
      }

      if (selectedIdRef.current !== schoolId) return

      let saved = result
      if (!refreshed) {
        try {
          saved = await getSchoolSubscription(schoolId)
        } catch {
          saved = result
        }
      }
      setSubscription(saved)
      setSubscriptionForm({
        plan_name: saved?.plan_name || payload.plan_name,
        duration_days: saved?.duration_days ?? payload.duration_days,
        max_active_students: saved?.max_active_students ?? payload.max_active_students,
        max_active_teachers: saved?.max_active_teachers ?? payload.max_active_teachers,
        max_active_form_master_assignments: saved?.max_active_form_master_assignments ?? payload.max_active_form_master_assignments,
      })
      subscriptionRequestRef.current = { key: '', fingerprint: '' }
      if (reloadSchools) {
        void Promise.resolve(reloadSchools()).catch(() => {})
      }
      const messages = {
        activate: 'Subscription activated successfully',
        update: 'Subscription updated successfully',
        renew: 'Subscription renewed successfully.',
      }
      setSubscriptionActionMessage(messages[action])
    } catch (error) {
      setSubscriptionActionError(getApiErrorMessage(error, 'Could not update subscription.'))
    } finally {
      subscriptionActionInFlightRef.current = false
      setBusyAction('')
    }
  }


  if (!isPlatformUser) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School module · Phase 5"
          title="Schools"
          description="Platform administration for school registration, lifecycle, and initial administrator provisioning."
        />
        <Card className="p-6">
          <EmptyState
            icon={Shield}
            title="Platform access required"
            description="School registration and lifecycle management are available only to platform administrators. School-scoped users can view their assigned tenant context in the application header."
          />
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
            <p><span className="font-semibold">Current user:</span> {user?.full_name || user?.email}</p>
            <p><span className="font-semibold">Role:</span> {user?.role?.code || '—'}</p>
            <p><span className="font-semibold">School:</span> {tenantContext?.school?.name || user?.school?.name || 'None'}</p>
          </div>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School module · Phase 5"
        title="Schools"
        description="Register schools, manage lifecycle status, provision initial administrators, and select tenant context for platform work."
        actions={
          <Button variant="secondary" size="sm" onClick={() => refreshAll()} disabled={isLoading}>
            <RefreshCw className={cn('h-3.5 w-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">Tenant context</h2>
          <p className="mt-1 text-sm text-slate-600">
            Platform users have no implicit school access. Select a school to scope school-owned API requests with <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">X-School-Id</code>.
          </p>
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-slate-500">Context scope</dt>
              <dd className="font-medium text-slate-900">{tenantContext?.scope || '—'}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Selected by platform</dt>
              <dd className="font-medium text-slate-900">{tenantContext?.selected_by_platform ? 'Yes' : 'No'}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-500">Active school</dt>
              <dd className="font-medium text-slate-900">
                {tenantContext?.school ? `${tenantContext.school.name} (${tenantContext.school.code})` : 'Platform context (no school selected)'}
              </dd>
            </div>
          </dl>
          <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center">
            <Select
              aria-label="Select tenant school"
              value={selectedSchoolId || ''}
              onChange={(e) => handleTenantSelect(e.target.value)}
            >
              <option value="">Platform context (no school)</option>
              {schools.map((school) => (
                <option key={school.id} value={school.id}>
                  {school.code} — {school.name} ({school.status})
                </option>
              ))}
            </Select>
            {selectedSchoolId ? (
              <Button variant="secondary" size="sm" onClick={() => handleTenantSelect('')}>
                Clear
              </Button>
            ) : null}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-brand-700" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-900">Register school</h2>
          </div>
          <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={handleCreateSchool}>
            <Field label="School name" htmlFor="create-name">
              <Input id="create-name" required value={createForm.name} onChange={(e) => setCreateForm((f) => ({ ...f, name: e.target.value }))} />
            </Field>
            <Field label="Code" htmlFor="create-code" hint="Uppercase letters, numbers, _ or -">
              <Input id="create-code" required value={createForm.code} onChange={(e) => setCreateForm((f) => ({ ...f, code: e.target.value }))} />
            </Field>
            <Field label="Type" htmlFor="create-type">
              <Select id="create-type" value={createForm.school_type} onChange={(e) => setCreateForm((f) => ({ ...f, school_type: e.target.value }))}>
                {schoolTypes.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}
              </Select>
            </Field>
            <Field label="Email" htmlFor="create-email">
              <Input id="create-email" type="email" value={createForm.email} onChange={(e) => setCreateForm((f) => ({ ...f, email: e.target.value }))} />
            </Field>
            <Field label="Principal name" htmlFor="create-principal">
              <Input id="create-principal" value={createForm.principal_name} onChange={(e) => setCreateForm((f) => ({ ...f, principal_name: e.target.value }))} />
            </Field>
            <Field label="Phone" htmlFor="create-phone">
              <Input id="create-phone" value={createForm.phone} onChange={(e) => setCreateForm((f) => ({ ...f, phone: e.target.value }))} />
            </Field>
            <div className="sm:col-span-2">
              <Button type="submit" disabled={busyAction === 'create'}>
                {busyAction === 'create' ? 'Creating...' : 'Create school'}
              </Button>
            </div>
          </form>
        </Card>
      </div>

      {actionError ? <ErrorState title="Action failed" description={actionError} /> : null}
      {actionMessage ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
          {actionMessage}
        </div>
      ) : null}

      <Card className="p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-slate-900">User management</h2>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              View accounts and reset a user&apos;s password when needed. The user will be required to set a new password at next sign-in.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => loadUserList()} disabled={usersLoading}>
            <RefreshCw className={cn('h-3.5 w-3.5', usersLoading && 'animate-spin')} aria-hidden="true" />
            Refresh users
          </Button>
        </div>

        {userActionError ? <div className="mt-4"><ErrorState title="User action failed" description={userActionError} /></div> : null}
        {userActionMessage ? (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
            {userActionMessage}
          </div>
        ) : null}

        {usersLoading ? (
          <div className="flex justify-center py-10"><Spinner label="Loading users" /></div>
        ) : usersError ? (
          <div className="mt-4"><ErrorState title="Unable to load users" description={usersError} onRetry={() => loadUserList()} /></div>
        ) : users.length === 0 ? (
          <div className="mt-4">
            <EmptyState icon={Users} title="No users found" description="User accounts will appear here when available." />
          </div>
        ) : (
          <div className="mt-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <Field label="Search users" htmlFor="user-search" hint="Name, username, or email"><Input id="user-search" type="search" placeholder="Search name or email" value={userSearch} onChange={(e) => setUserSearch(e.target.value)} /></Field>
                <Field label="Role" htmlFor="user-role-filter"><Select id="user-role-filter" value={userRoleFilter} onChange={(e)=>setUserRoleFilter(e.target.value)}><option value="">All roles</option>{userRoleOptions.map((r)=><option key={r} value={r}>{r}</option>)}</Select></Field>
                <Field label="Status" htmlFor="user-status-filter"><Select id="user-status-filter" value={userStatusFilter} onChange={(e)=>setUserStatusFilter(e.target.value)}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></Select></Field>
                <Field label="School" htmlFor="user-school-filter"><Select id="user-school-filter" value={userSchoolFilter} onChange={(e)=>setUserSchoolFilter(e.target.value)}><option value="">All schools</option>{userSchoolOptions.map((s)=><option key={s} value={s}>{s}</option>)}</Select></Field>
                <Field label="Sort by" htmlFor="user-sort"><Select id="user-sort" value={userSort} onChange={(e)=>setUserSort(e.target.value)}><option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option><option value="created_desc">Date added (newest)</option><option value="created_asc">Date added (oldest)</option></Select></Field>
                <div className="sm:col-span-2 lg:col-span-5 flex items-center justify-between text-xs text-slate-500"><span>Showing {filteredUsers.length} of {users.length} users</span>{hasUserControls ? <Button size="sm" variant="ghost" onClick={()=>{ setUserSearch(''); setUserRoleFilter(''); setUserStatusFilter(''); setUserSchoolFilter(''); setUserSort('name_asc') }}>Clear all</Button> : null}</div>
              </div>
              {filteredUsers.length === 0 ? (
                <p className="mt-4 text-sm text-slate-600">No users match your search and filters.</p>
              ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                      <th className="px-3 py-2 font-semibold">Name</th>
                      <th className="px-3 py-2 font-semibold">Login (email)</th>
                      <th className="px-3 py-2 font-semibold">School</th>
                      <th className="px-3 py-2 font-semibold">Role / status</th>
                      <th className="px-3 py-2 font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredUsers.map((u) => {
                  const isSelf = u.id === user?.id
                  const resetting = resetTargetId === u.id
                  return (
                    <tr key={u.id} className="align-top">
                      <td className="px-3 py-3 text-slate-900">{u.full_name || '-'}</td>
                      <td className="px-3 py-3 break-all text-slate-700">{u.email}</td>
                      <td className="px-3 py-3 text-slate-700">{u.school?.name || u.school?.code || 'Platform'}</td>
                      <td className="px-3 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant="neutral">{u.role?.name || u.role?.code || 'User'}</Badge>
                          <Badge variant={u.is_active ? 'success' : 'danger'}>{u.is_active ? 'Active' : 'Disabled'}</Badge>
                          {u.must_change_password ? <Badge variant="warning">Password change required</Badge> : null}
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        {isSelf ? (
                          <span className="text-xs text-slate-500">Use your Account page to change your own password.</span>
                        ) : (
                          <div className="space-y-2">
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => (resetting ? closeResetForm() : openResetForm(u.id))}
                              disabled={busyAction !== '' && busyAction !== `reset:${u.id}`}
                            >
                              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                              {resetting ? 'Cancel' : 'Reset password'}
                            </Button>
                            {resetting ? (
                              <form
                                className="mt-2 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3"
                                onSubmit={(e) => handleResetUserPassword(e, u)}
                              >
                                <p className="text-xs text-slate-600">
                                  Set a temporary password for <span className="font-medium">{u.email}</span>. It will not be shown after saving.
                                </p>
                                <Field label="Temporary password" htmlFor={`reset-temp-${u.id}`} hint="Minimum 12 characters">
                                  <Input
                                    id={`reset-temp-${u.id}`}
                                    type="password"
                                    required
                                    minLength={12}
                                    autoComplete="new-password"
                                    value={resetForm.temporary_password}
                                    onChange={(e) => setResetForm((f) => ({ ...f, temporary_password: e.target.value }))}
                                  />
                                </Field>
                                <Field label="Confirm temporary password" htmlFor={`reset-confirm-${u.id}`}>
                                  <Input
                                    id={`reset-confirm-${u.id}`}
                                    type="password"
                                    required
                                    minLength={12}
                                    autoComplete="new-password"
                                    value={resetForm.confirm_temporary_password}
                                    onChange={(e) => setResetForm((f) => ({ ...f, confirm_temporary_password: e.target.value }))}
                                  />
                                </Field>
                                <div className="flex gap-2">
                                  <Button type="submit" size="sm" disabled={busyAction === `reset:${u.id}`}>
                                    {busyAction === `reset:${u.id}` ? 'Saving...' : 'Save temporary password'}
                                  </Button>
                                  <Button type="button" size="sm" variant="ghost" onClick={closeResetForm}>
                                    Cancel
                                  </Button>
                                </div>
                              </form>
                            ) : null}
                          </div>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
              </div>
            )}
          </div>
        )}
      </Card>

      <div className="grid gap-6 xl:grid-cols-[1fr_1.1fr]">
        <Card className="p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Registered schools</h2>
              <div className="flex flex-wrap items-center gap-2">
                <Input aria-label="Search schools" placeholder="Search name or code" value={schoolSearch} onChange={(e)=>setSchoolSearch(e.target.value)} className="mt-0 sm:w-52" />
                <Select aria-label="Filter by status" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="mt-0 sm:w-40">
                  <option value="">All statuses</option>
                  <option value="pending">Pending</option>
                  <option value="active">Active</option>
                  <option value="suspended">Suspended</option>
                </Select>
                <Select aria-label="Sort schools" value={schoolSort} onChange={(e)=>setSchoolSort(e.target.value)} className="mt-0 sm:w-44">
                  <option value="name_asc">Name (A-Z)</option>
                  <option value="name_desc">Name (Z-A)</option>
                  <option value="created_desc">Date added (newest)</option>
                  <option value="created_asc">Date added (oldest)</option>
                </Select>
                {hasSchoolControls ? <Button size="sm" variant="ghost" onClick={()=>{ setSchoolSearch(''); setStatusFilter(''); setSchoolSort('name_asc') }}>Clear all</Button> : null}
              </div>
          </div>

          {isLoading ? (
            <div className="flex justify-center py-10"><Spinner label="Loading schools" /></div>
          ) : loadError ? (
            <ErrorState title="Unable to load schools" description={loadError} onRetry={() => loadSchoolList(statusFilter)} />
            ) : filteredSchools.length === 0 ? (
              <EmptyState icon={Building2} title="No matching schools" description="Try adjusting or clearing your search and filters." />
            ) : (
              <ul className="mt-4 space-y-2">
                {filteredSchools.map((school) => (
                <li key={school.id}>
                  <button
                    type="button"
                    onClick={() => selectSchoolRow(school)}
                    className={cn(
                      'w-full rounded-lg border px-4 py-3 text-left transition-colors',
                      selectedId === school.id
                        ? 'border-brand-300 bg-brand-50/50'
                        : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50',
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">{school.name}</p>
                        <p className="text-xs text-slate-500">{school.code} · {formatSchoolType(school.school_type)}</p>
                      </div>
                      <Badge variant={statusVariants[school.status] || 'neutral'}>{formatStatus(school.status)}</Badge>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="p-5">
          {!selectedSchool || !editForm ? (
            <EmptyState icon={Building2} title="Select a school" description="Choose a school to view details, update information, manage status, or create its initial administrator." />
          ) : (
            <div className="space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">{selectedSchool.name}</h2>
                  <p className="text-sm text-slate-500">{selectedSchool.code} · {selectedSchool.id}</p>
                </div>
                <Badge variant={statusVariants[selectedSchool.status] || 'neutral'}>{formatStatus(selectedSchool.status)}</Badge>
              </div>

              <div className="flex flex-wrap gap-2">
                {selectedSchool.status === 'pending' ? (
                  <Button size="sm" onClick={() => handleStatusAction('activate')} disabled={busyAction !== ''}>
                    <PlayCircle className="h-4 w-4" aria-hidden="true" /> Activate
                  </Button>
                ) : null}
                {selectedSchool.status === 'active' ? (
                  <Button size="sm" variant="secondary" onClick={() => handleStatusAction('suspend')} disabled={busyAction !== ''}>
                    <PauseCircle className="h-4 w-4" aria-hidden="true" /> Suspend
                  </Button>
                ) : null}
                {selectedSchool.status === 'suspended' ? (
                  <Button size="sm" onClick={() => handleStatusAction('reactivate')} disabled={busyAction !== ''}>
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> Reactivate
                  </Button>
                ) : null}
                <Button
                  size="sm"
                  variant={selectedSchoolId === selectedSchool.id ? 'secondary' : 'ghost'}
                  onClick={() => handleTenantSelect(selectedSchoolId === selectedSchool.id ? '' : selectedSchool.id)}
                >
                  {selectedSchoolId === selectedSchool.id ? 'Clear tenant selection' : 'Use as tenant context'}
                </Button>
              </div>

              <form className="space-y-3 border-t border-slate-200 pt-5" onSubmit={handleUpdateSchool}>
                <h3 className="text-sm font-semibold text-slate-900">Update school</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Name" htmlFor="edit-name"><Input id="edit-name" required value={editForm.name} onChange={(e) => setEditForm((f) => ({ ...f, name: e.target.value }))} /></Field>
                  <Field label="Type" htmlFor="edit-type">
                    <Select id="edit-type" value={editForm.school_type} onChange={(e) => setEditForm((f) => ({ ...f, school_type: e.target.value }))}>
                      {schoolTypes.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}
                    </Select>
                  </Field>
                  <Field label="Motto" htmlFor="edit-motto"><Input id="edit-motto" value={editForm.motto} onChange={(e) => setEditForm((f) => ({ ...f, motto: e.target.value }))} /></Field>
                  <Field label="Principal" htmlFor="edit-principal"><Input id="edit-principal" value={editForm.principal_name} onChange={(e) => setEditForm((f) => ({ ...f, principal_name: e.target.value }))} /></Field>
                  <Field label="Email" htmlFor="edit-email"><Input id="edit-email" type="email" value={editForm.email} onChange={(e) => setEditForm((f) => ({ ...f, email: e.target.value }))} /></Field>
                  <Field label="Phone" htmlFor="edit-phone"><Input id="edit-phone" value={editForm.phone} onChange={(e) => setEditForm((f) => ({ ...f, phone: e.target.value }))} /></Field>
                  <Field label="Address" htmlFor="edit-address"><Input id="edit-address" value={editForm.address} onChange={(e) => setEditForm((f) => ({ ...f, address: e.target.value }))} /></Field>
                  <Field label="State" htmlFor="edit-state"><Input id="edit-state" value={editForm.state} onChange={(e) => setEditForm((f) => ({ ...f, state: e.target.value }))} /></Field>
                  <Field label="LGA" htmlFor="edit-lga"><Input id="edit-lga" value={editForm.lga} onChange={(e) => setEditForm((f) => ({ ...f, lga: e.target.value }))} /></Field>
                </div>
                <Button type="submit" variant="secondary" disabled={busyAction === 'update'}>
                  {busyAction === 'update' ? 'Saving...' : 'Save changes'}
                </Button>
              </form>

              <div className="space-y-3 border-t border-slate-200 pt-5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">Subscription</h3>
                  {subscription ? <Badge variant={subscription.status === 'expired' ? 'danger' : subscription.status === 'active' ? 'success' : 'warning'}>{formatStatus(subscription.status)}</Badge> : null}
                </div>
                {subscriptionLoading ? <p className="text-sm text-slate-500">Loading subscription...</p> : null}
                {subscriptionActionError ? <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800" role="alert">{subscriptionActionError}</p> : null}
                {subscriptionActionMessage ? <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">{subscriptionActionMessage}</p> : null}
                {!subscriptionLoading && !subscription ? <p className="text-sm text-slate-500">Subscription details unavailable. Enter plan values and retry.</p> : null}
                {!subscriptionLoading ? (
                  <div className="space-y-3">
                    {subscription ? (
                      <div className="grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
                        <p><span className="font-medium text-slate-700">Plan:</span> {subscription.plan_name || 'Not configured'}</p>
                        <p><span className="font-medium text-slate-700">State:</span> {formatStatus(subscription.provisioning_state)}</p>
                        <p><span className="font-medium text-slate-700">Starts:</span> {formatDateTime(subscription.starts_at_local || subscription.starts_at)}</p>
                        <p><span className="font-medium text-slate-700">Expires:</span> {formatDateTime(subscription.expires_at_local || subscription.expires_at)}</p>
                        <p><span className="font-medium text-slate-700">Students:</span> {subscription.usage?.active_students ?? 0} / {subscription.max_active_students ?? '-'}</p>
                        <p><span className="font-medium text-slate-700">Teachers:</span> {subscription.usage?.active_teachers ?? 0} / {subscription.max_active_teachers ?? '-'}</p>
                        <p><span className="font-medium text-slate-700">Form masters:</span> {subscription.usage?.active_form_master_assignments ?? 0} / {subscription.max_active_form_master_assignments ?? '-'}</p>
                        <p><span className="font-medium text-slate-700">Days remaining:</span> {subscription.days_remaining ?? '-'}</p>
                      </div>
                    ) : null}
                    {subscription?.renewal_notice ? <p className="text-xs text-amber-700">Renewal notice: plan expires within 7 days.</p> : null}
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="Plan name" htmlFor="sub-plan"><Input id="sub-plan" value={subscriptionForm.plan_name} onChange={(e) => setSubscriptionForm((f) => ({ ...f, plan_name: e.target.value }))} /></Field>
                      <Field label="Duration (days)" htmlFor="sub-days"><Input id="sub-days" type="number" min="1" value={subscriptionForm.duration_days} onChange={(e) => setSubscriptionForm((f) => ({ ...f, duration_days: e.target.value }))} /></Field>
                      <Field label="Max active students" htmlFor="sub-students"><Input id="sub-students" type="number" min="0" value={subscriptionForm.max_active_students} onChange={(e) => setSubscriptionForm((f) => ({ ...f, max_active_students: e.target.value }))} /></Field>
                      <Field label="Max active teachers" htmlFor="sub-teachers"><Input id="sub-teachers" type="number" min="0" value={subscriptionForm.max_active_teachers} onChange={(e) => setSubscriptionForm((f) => ({ ...f, max_active_teachers: e.target.value }))} /></Field>
                      <Field label="Max form-master assignments" htmlFor="sub-form"><Input id="sub-form" type="number" min="0" value={subscriptionForm.max_active_form_master_assignments} onChange={(e) => setSubscriptionForm((f) => ({ ...f, max_active_form_master_assignments: e.target.value }))} /></Field>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" onClick={() => handleSubscriptionAction('combined')} disabled={busyAction !== '' || !subscriptionForm.plan_name.trim()}>
                        {busyAction === 'subscription-activate'
                          ? 'Activating…'
                          : busyAction === 'subscription-update'
                            ? 'Updating…'
                            : subscription?.provisioning_state === 'configured'
                              ? 'Update/Activate'
                              : 'Activate plan'}
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => handleSubscriptionAction('renew')} disabled={busyAction !== '' || !subscriptionForm.plan_name.trim()}>
                        {busyAction === 'subscription-renew' ? 'Renewing…' : 'Renew plan'}
                      </Button>
                    </div>
                  </div>
                ) : null}
              </div>

              <form className="space-y-3 border-t border-slate-200 pt-5" onSubmit={handleCreateAdmin}>
                <div className="flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-brand-700" aria-hidden="true" />
                  <h3 className="text-sm font-semibold text-slate-900">Create initial school administrator</h3>
                </div>
                <p className="text-xs text-slate-500">Available for schools that do not yet have a school administrator.</p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="First name" htmlFor="admin-first"><Input id="admin-first" required value={adminForm.first_name} onChange={(e) => setAdminForm((f) => ({ ...f, first_name: e.target.value }))} /></Field>
                  <Field label="Last name" htmlFor="admin-last"><Input id="admin-last" required value={adminForm.last_name} onChange={(e) => setAdminForm((f) => ({ ...f, last_name: e.target.value }))} /></Field>
                  <Field label="Email" htmlFor="admin-email"><Input id="admin-email" type="email" required value={adminForm.email} onChange={(e) => setAdminForm((f) => ({ ...f, email: e.target.value }))} /></Field>
                  <Field label="Phone" htmlFor="admin-phone"><Input id="admin-phone" value={adminForm.phone} onChange={(e) => setAdminForm((f) => ({ ...f, phone: e.target.value }))} /></Field>
                  <div className="sm:col-span-2">
                    <Field label="Password" htmlFor="admin-password" hint="Minimum 12 characters">
                      <Input id="admin-password" type="password" required minLength={12} value={adminForm.password} onChange={(e) => setAdminForm((f) => ({ ...f, password: e.target.value }))} />
                    </Field>
                  </div>
                </div>
                <Button type="submit" disabled={busyAction === 'admin'}>
                  {busyAction === 'admin' ? 'Creating...' : 'Create initial administrator'}
                </Button>
              </form>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
