import { LoaderCircle } from 'lucide-react'

import { cn } from '../../utils/cn'

export function Spinner({ className, label = 'Loading' }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-slate-500" role="status">
      <LoaderCircle className={cn('h-4 w-4 animate-spin', className)} aria-hidden="true" />
      <span className="sr-only">{label}</span>
    </span>
  )
}
