import { ArrowLeft, LayoutGrid } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { PageHeader } from '../components/ui/PageHeader'
import { buttonStyles } from '../components/ui/buttonStyles'
import { moduleIcons, moduleNavigation } from '../utils/navigation'
import { NotFoundPage } from './NotFoundPage'

export function ComingSoonPage() {
  const { moduleId } = useParams()
  const module = moduleNavigation.find((item) => item.id === moduleId)

  if (!module) {
    return <NotFoundPage />
  }

  const Icon = moduleIcons[module.id] ?? LayoutGrid

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School module"
        title={module.name}
        description={module.description}
      />

      <Card>
        <EmptyState
          icon={Icon}
          title={`${module.name} is not available in this build`}
          description="This module route is not currently enabled in the application shell. Check the roadmap or return to the overview for available modules."
          action={
            <div className="flex flex-wrap items-center justify-center gap-2">
              <Link to="/roadmap" className={buttonStyles({ size: 'sm' })}>
                View the roadmap
              </Link>
              <Link to="/overview" className={buttonStyles({ variant: 'secondary', size: 'sm' })}>
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Back to overview
              </Link>
            </div>
          }
        />
      </Card>
    </div>
  )
}
