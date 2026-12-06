import { CheckCircle2, Circle, Clock3 } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { cn } from '../utils/cn'
import { roadmapPhases } from '../utils/navigation'

const statusMeta = {
  completed: { label: 'Complete', variant: 'success', icon: CheckCircle2 },
  next: { label: 'Next', variant: 'brand', icon: Clock3 },
  planned: { label: 'Planned', variant: 'neutral', icon: Circle },
}

export function RoadmapPage() {
  const completedPhases = roadmapPhases.filter((phase) => phase.status === 'completed')
  const completedCount = completedPhases.length
  const lastCompletedPhase = completedPhases[completedPhases.length - 1]?.phase ?? 0
  const nextPhase = roadmapPhases.find((phase) => phase.status === 'next')?.phase
  const progress = Math.round((completedCount / roadmapPhases.length) * 100)

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Delivery plan"
        title="Product roadmap"
        description={`EduSphere is delivered in reviewed phases. Backend phases 1 through ${lastCompletedPhase} are complete; approved frontend module screens (Schools, Academics, Teachers, Students, Results, Reports, Attendance, Fees, Dashboard, Payments, School settings) are implemented on the authenticated shell.`}
      />

      <Card className="p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-semibold text-slate-900">
              {completedCount} of {roadmapPhases.length} phases complete
            </p>
            <p className="mt-1 text-sm text-slate-600">
              Current phase:{' '}
              <span className="font-semibold text-brand-700">
                {nextPhase
                  ? `Phase ${lastCompletedPhase} complete � Phase ${nextPhase} next`
                  : `Phase ${lastCompletedPhase} complete � All planned phases delivered`}
              </span>
            </p>
          </div>
          <span className="text-2xl font-semibold tracking-tight text-slate-900">{progress}%</span>
        </div>
        <div
          className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100"
          role="progressbar"
          aria-valuenow={progress}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Roadmap progress"
        >
          <div
            className="h-full rounded-full bg-brand-600 transition-[width]"
            style={{ width: `${progress}%` }}
          />
        </div>
      </Card>

      <ol className="space-y-3">
        {roadmapPhases.map((phase) => {
          const meta = statusMeta[phase.status] ?? statusMeta.planned
          const Icon = meta.icon
          const isCompleted = phase.status === 'completed'
          const isNext = phase.status === 'next'

          return (
            <li key={phase.phase}>
              <Card
                className={cn(
                  'flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between',
                  isCompleted && 'border-emerald-200 bg-emerald-50/40',
                  isNext && 'border-brand-200 bg-brand-50/40',
                )}
              >
                <div className="flex min-w-0 items-start gap-4">
                  <div
                    className={cn(
                      'mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold ring-1 ring-inset',
                      isCompleted
                        ? 'bg-emerald-100 text-emerald-700 ring-emerald-200'
                        : isNext
                          ? 'bg-brand-100 text-brand-800 ring-brand-200'
                          : 'bg-slate-100 text-slate-500 ring-slate-200',
                    )}
                  >
                    {phase.phase}
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-slate-900">{phase.title}</h2>
                      <Badge variant={meta.variant}>
                        <Icon className="h-3 w-3" aria-hidden="true" />
                        {meta.label}
                      </Badge>
                    </div>
                    <p className="mt-1 text-sm leading-6 text-slate-600">{phase.description}</p>
                  </div>
                </div>
                <span className="shrink-0 text-xs font-medium text-slate-400">
                  Phase {phase.phase}
                </span>
              </Card>
            </li>
          )
        })}
      </ol>

      <p className="rounded-xl border border-slate-200 bg-white px-5 py-4 text-sm leading-6 text-slate-600">
        No phase begins automatically. Each phase ends with a completion report and awaits
        explicit approval before implementation continues.
      </p>
    </div>
  )
}
