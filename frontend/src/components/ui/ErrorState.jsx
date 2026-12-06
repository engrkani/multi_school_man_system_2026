import { AlertTriangle } from 'lucide-react'

import { EmptyState } from './EmptyState'
import { Button } from './Button'

export function ErrorState({ title = 'Something went wrong', description, onRetry }) {
  return (
    <div className="rounded-xl border border-red-100 bg-white">
      <EmptyState
        icon={AlertTriangle}
        tone="danger"
        title={title}
        description={description}
        action={
          onRetry ? (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              Try again
            </Button>
          ) : null
        }
      />
    </div>
  )
}
