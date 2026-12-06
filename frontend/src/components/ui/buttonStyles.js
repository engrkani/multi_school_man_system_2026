import { cn } from '../../utils/cn'

const variantStyles = {
  primary:
    'bg-brand-700 text-white shadow-sm hover:bg-brand-800 focus-visible:outline-brand-700 disabled:bg-brand-700/50',
  secondary:
    'border border-slate-300 bg-white text-slate-700 shadow-sm hover:border-slate-400 hover:bg-slate-50 focus-visible:outline-slate-500 disabled:text-slate-400',
  ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-slate-400',
  inverse:
    'bg-white text-slate-900 shadow-sm hover:bg-slate-100 focus-visible:outline-white disabled:bg-white/60',
  inverseGhost:
    'text-slate-300 hover:bg-white/10 hover:text-white focus-visible:outline-white disabled:text-slate-500',
}

const sizeStyles = {
  sm: 'h-9 gap-2 px-3 text-xs',
  md: 'h-10 gap-2 px-4 text-sm',
  lg: 'h-11 gap-2 px-5 text-sm',
}

export function buttonStyles({ variant = 'primary', size = 'md', className } = {}) {
  return cn(
    'inline-flex items-center justify-center rounded-lg font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed',
    variantStyles[variant],
    sizeStyles[size],
    className,
  )
}
