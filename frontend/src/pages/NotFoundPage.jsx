import { Compass } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { PageHeader } from '../components/ui/PageHeader'
import { buttonStyles } from '../components/ui/buttonStyles'

export function NotFoundPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="404"
        title="Page not found"
        description="The page you requested does not exist or may have moved."
      />
      <Card>
        <EmptyState
          icon={Compass}
          title="This route is not available"
          description="Check the address or use the navigation to return to a working area of the platform."
          action={
            <Link to="/overview" className={buttonStyles({ size: 'sm' })}>
              Return to overview
            </Link>
          }
        />
      </Card>
    </div>
  )
}
