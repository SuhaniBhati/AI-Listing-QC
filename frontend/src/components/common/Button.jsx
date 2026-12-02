import { forwardRef } from 'react'
import { Spinner } from './Loader'

const VARIANTS = {
  primary:
    'bg-brand-600 text-white shadow-sm hover:bg-brand-700 focus-visible:outline-brand-600',
  secondary:
    'bg-white text-slate-700 border-slate-300 shadow-sm hover:bg-slate-50 focus-visible:outline-brand-600',
  danger: 'bg-red-600 text-white shadow-sm hover:bg-red-700 focus-visible:outline-red-600',
  success:
    'bg-emerald-600 text-white shadow-sm hover:bg-emerald-700 focus-visible:outline-emerald-600',
  ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-brand-600',
}

const SIZES = {
  sm: 'px-3 py-1.5 text-sm gap-1.5',
  md: 'px-4 py-2 text-sm gap-2',
  lg: 'px-5 py-2.5 text-base gap-2',
  icon: 'p-2 text-sm', // icon-only buttons must pass aria-label
}

/**
 * `as` lets the button render another element (e.g. react-router's Link):
 *   <Button as={Link} to="/check">New check</Button>
 */
const Button = forwardRef(function Button(
  {
    as: Component = 'button',
    variant = 'primary',
    size = 'md',
    loading = false,
    disabled = false,
    icon: Icon,
    iconPosition = 'left',
    type,
    className = '',
    children,
    ...rest
  },
  ref,
) {
  const isButton = Component === 'button'
  const isDisabled = disabled || loading

  const classes = [
    'inline-flex cursor-pointer items-center justify-center rounded-lg border border-transparent font-medium',
    'transition-colors focus-visible:outline-2 focus-visible:outline-offset-2',
    'disabled:cursor-not-allowed disabled:opacity-60',
    VARIANTS[variant] ?? VARIANTS.primary,
    SIZES[size] ?? SIZES.md,
    !isButton && isDisabled ? 'pointer-events-none opacity-60' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  const stateProps = isButton
    ? { type: type || 'button', disabled: isDisabled }
    : { 'aria-disabled': isDisabled || undefined, tabIndex: isDisabled ? -1 : rest.tabIndex }

  const iconNode = loading ? (
    <Spinner />
  ) : Icon ? (
    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
  ) : null

  return (
    <Component ref={ref} className={classes} aria-busy={loading || undefined} {...rest} {...stateProps}>
      {iconPosition === 'left' && iconNode}
      {children}
      {iconPosition === 'right' && iconNode}
    </Component>
  )
})

export default Button