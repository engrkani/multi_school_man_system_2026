import { Link } from 'react-router-dom'

import { cn } from '../utils/cn'
import { getOverallHealth, overallHealthMeta } from '../utils/health'

export function HealthStatusPill({ api, database, className }) {
  const overall = getOverallHealth(api, database)
  const meta = overallHealthMeta[overall]

  return (
    <Link
      to="/system-status"
      className={cn(
        'inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm transition-colors hover:border-slate-300 hover:text-slate-900',
        className,
      )}
      aria-label={`System status: ${meta.label}`}
    >
      <span className={cn('h-2 w-2 rounded-full', meta.dotClassName)} aria-hidden="true" />
      <span>{meta.label}</span>
    </Link>
  )
}
