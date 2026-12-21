export default function Loading() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="h-4 w-24 rounded bg-surface-card" />
      <div className="h-10 w-64 rounded bg-surface-card" />
      <div className="h-4 w-96 max-w-full rounded bg-surface-card" />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="h-24 rounded-xl bg-surface-card" />
        <div className="h-24 rounded-xl bg-surface-card" />
        <div className="h-24 rounded-xl bg-surface-card" />
      </div>
      <div className="h-72 rounded-xl bg-surface-card" />
    </div>
  );
}
