export default function MapPlaceholder({ className = 'h-full' }: { className?: string }) {
  return (
    <div className={`flex w-full items-center justify-center bg-surface text-sm text-muted ${className}`}>
      Загружаем карту…
    </div>
  )
}
