export const overallHealthMeta = {
  checking: {
    label: 'Checking systems',
    tone: 'neutral',
    dotClassName: 'bg-slate-400',
  },
  operational: {
    label: 'All systems operational',
    tone: 'success',
    dotClassName: 'bg-emerald-500',
  },
  degraded: {
    label: 'Database unavailable',
    tone: 'warning',
    dotClassName: 'bg-amber-500',
  },
  offline: {
    label: 'API unavailable',
    tone: 'danger',
    dotClassName: 'bg-red-500',
  },
}

export function getOverallHealth(api, database) {
  if (!api && !database) {
    return 'checking'
  }

  if (api?.status === 'online' && database?.status === 'online') {
    return 'operational'
  }

  if (api?.status === 'online') {
    return 'degraded'
  }

  return 'offline'
}

export function formatDateTime(value) {
  if (!value) {
    return 'Not checked yet'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return 'Not checked yet'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}
