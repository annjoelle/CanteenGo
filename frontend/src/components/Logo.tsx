import { BellLogo } from './Icons'

export function LogoTile({ size = 40 }: { size?: number }) {
  return (
    <span className="logo-tile" style={{ width: size, height: size }}>
      <BellLogo width={size * 0.72} height={size * 0.72} />
    </span>
  )
}

export function Wordmark({ size = 'md' }: { size?: 'md' | 'lg' }) {
  return (
    <span className={`wordmark wordmark--${size}`}>
      <LogoTile size={size === 'lg' ? 56 : 30} />
      <span>CanteenGo</span>
    </span>
  )
}
