import { cn } from '../../utils/cn'

export function EmptyState({ icon: Icon, title, description, action, tone = 'neutral' }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      {Icon ? (
        <div
          className={cn(
            'flex h-12 w-12 items-center justify-center rounded-xl ring-1 ring-inset',
            tone === 'danger'
              ? 'bg-red-50 text-red-600 ring-red-100'
              : 'bg-slate-100 text-slate-500 ring-slate-200',
          )}
        >
          <Icon className="h-6 w-6" aria-hidden="true" />
        </div>
      ) : null}
      <h2 className="mt-4 text-base font-semibold text-slate-900">{title}</h2>
      <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-500">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  )
}
