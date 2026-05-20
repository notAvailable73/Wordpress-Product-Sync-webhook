import { Link, Outlet } from "react-router-dom";

export default function Layout() {
  return (
    <div className="min-h-full flex flex-col">
      <header className="bg-white border-b border-ink-200">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-md bg-ink-900 text-white grid place-items-center font-bold">
              W
            </div>
            <div>
              <div className="font-semibold text-ink-900">WooSync</div>
              <div className="text-xs text-ink-600">Webhook sync console</div>
            </div>
          </Link>
          <nav className="text-sm flex gap-4">
            <Link to="/" className="text-ink-600 hover:text-ink-900">
              Tenants
            </Link>
            <Link
              to="/onboard"
              className="text-ink-900 font-medium hover:underline"
            >
              + Add my store
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1">
        <div className="max-w-6xl mx-auto px-6 py-8">
          <Outlet />
        </div>
      </main>
      <footer className="bg-white border-t border-ink-200 py-4">
        <div className="max-w-6xl mx-auto px-6 text-xs text-ink-600">
          Prototype — anyone with the link can view all tenants.
        </div>
      </footer>
    </div>
  );
}
