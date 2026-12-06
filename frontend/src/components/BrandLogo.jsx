import { GraduationCap } from 'lucide-react'

import { cn } from '../utils/cn'

const toneStyles = {
  dark: {
    title: 'text-white',
    subtitle: 'text-slate-400',
  },
  light: {
    title: 'text-slate-900',
    subtitle: 'text-slate-500',
  },
}

export function BrandLogo({ compact = false, tone = 'dark', className }) {
  const styles = toneStyles[tone] ?? toneStyles.dark

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white shadow-lg shadow-brand-950/20 ring-1 ring-white/10">
        <GraduationCap className="h-5 w-5" aria-hidden="true" />
      </div>
      {!compact ? (
        <div className="min-w-0">
          <p
            className={cn(
              'font-display text-[15px] font-semibold tracking-tight',
              styles.title,
            )}
          >
            EduSphere
          </p>
          <p
            className={cn(
              'truncate text-[11px] font-medium uppercase tracking-[0.14em]',
              styles.subtitle,
            )}
          >
            Multi-School Platform
          </p>
        </div>
      ) : null}
    </div>
  )
}
