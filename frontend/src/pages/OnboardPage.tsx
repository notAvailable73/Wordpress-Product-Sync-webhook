import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import Wizard from "../components/Wizard";
import { connectTenant, seedTenant } from "../api/tenants";
import type { ConnectResponse } from "../types";
import { ApiError } from "../api/client";

const STEPS = [
  { key: "tenant", label: "Pick a slug" },
  { key: "submit", label: "Connect your store" },
  { key: "done", label: "All set" },
];

export default function OnboardPage() {
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [tenantId, setTenantId] = useState("");
  const [tenantName, setTenantName] = useState("");
  const [storeUrl, setStoreUrl] = useState("");
  const [consumerKey, setConsumerKey] = useState("");
  const [consumerSecret, setConsumerSecret] = useState("");

  const [submittingSlug, setSubmittingSlug] = useState(false);
  const [submittingCreds, setSubmittingCreds] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [connectResponse, setConnectResponse] =
    useState<ConnectResponse | null>(null);

  async function handleSeed(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmittingSlug(true);
    try {
      const res = await seedTenant({
        tenant_id: tenantId.trim(),
        name: tenantName.trim() || undefined,
      });
      setTenantId(res.tenant_id);
      setStep(1);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setStep(1);
      } else if (err instanceof ApiError && err.status === 404) {
        setError(
          "The /dev/tenants endpoint is disabled. Set ENABLE_DEV_ENDPOINTS=true on the backend.",
        );
      } else {
        setError((err as Error).message);
      }
    } finally {
      setSubmittingSlug(false);
    }
  }

  async function handleSubmitCreds(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmittingCreds(true);
    try {
      const res = await connectTenant(tenantId, {
        store_url: storeUrl.trim(),
        consumer_key: consumerKey.trim(),
        consumer_secret: consumerSecret.trim(),
      });
      setConnectResponse(res);
      setStep(2);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmittingCreds(false);
    }
  }

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-4">
        <Link to="/" className="text-sm text-ink-600 hover:text-ink-900">
          ← Back to tenants
        </Link>
      </div>
      <h1 className="text-2xl font-semibold text-ink-900 mb-2">
        Connect your WooCommerce store
      </h1>
      <p className="text-sm text-ink-600 mb-6">
        Three quick steps. Your keys are encrypted on the server and never sent
        anywhere else.
      </p>

      <Wizard steps={STEPS} current={step} />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {step === 0 && (
        <form
          onSubmit={handleSeed}
          className="rounded-lg border border-ink-200 bg-white p-6 space-y-4"
        >
          <div>
            <h2 className="font-semibold text-ink-900">
              Choose a tenant slug
            </h2>
            <p className="text-xs text-ink-600 mt-1">
              Lowercase letters, numbers, underscores, hyphens. This becomes the
              URL of your store's webhook endpoint.
            </p>
          </div>
          <label className="block">
            <span className="text-xs font-medium text-ink-800">
              Tenant ID (slug)
            </span>
            <input
              required
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
              pattern="^[a-z0-9][a-z0-9_-]*$"
              placeholder="myshop"
              className="mt-1 w-full px-3 py-2 rounded-md border border-ink-200 text-sm focus:outline-none focus:ring-2 focus:ring-ink-900/10"
            />
          </label>
          <label className="block">
            <span className="text-xs font-medium text-ink-800">
              Display name (optional)
            </span>
            <input
              value={tenantName}
              onChange={(e) => setTenantName(e.target.value)}
              placeholder="My Shop"
              className="mt-1 w-full px-3 py-2 rounded-md border border-ink-200 text-sm focus:outline-none focus:ring-2 focus:ring-ink-900/10"
            />
          </label>
          <div className="flex justify-end gap-2">
            <button
              type="submit"
              disabled={submittingSlug}
              className="px-4 py-2 rounded-md bg-ink-900 text-white text-sm font-medium hover:bg-ink-800 disabled:opacity-60"
            >
              {submittingSlug ? "Creating…" : "Continue"}
            </button>
          </div>
        </form>
      )}

      {step === 1 && (
        <form
          onSubmit={handleSubmitCreds}
          className="rounded-lg border border-ink-200 bg-white p-6 space-y-6"
        >
          <div>
            <h2 className="font-semibold text-ink-900">
              Connect your WooCommerce store
            </h2>
            <p className="text-xs text-ink-600 mt-1">
              Generate a Read/Write key pair in WooCommerce, then paste it
              below. We'll register 4 webhooks and kick off the initial product
              sync.
            </p>
          </div>

          <div className="rounded-md border border-ink-200 bg-ink-50 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-ink-800 mb-2">
              How to get your keys
            </h3>
            <ol className="list-decimal list-inside space-y-1 text-sm text-ink-800">
              <li>
                Open your WordPress admin → <strong>WooCommerce</strong> →{" "}
                <strong>Settings</strong> → <strong>Advanced</strong> →{" "}
                <strong>REST API</strong>.
              </li>
              <li>
                Click <strong>Add key</strong>.
              </li>
              <li>
                Description: <code>WooSync</code>. User: yourself. Permissions:{" "}
                <strong>Read/Write</strong>.
              </li>
              <li>
                Click <strong>Generate API key</strong>.
              </li>
              <li>
                Copy the <strong>Consumer Key</strong> (<code>ck_…</code>) and{" "}
                <strong>Consumer Secret</strong> (<code>cs_…</code>). They are
                only shown once.
              </li>
            </ol>
          </div>

          <div className="space-y-4">
            <label className="block">
              <span className="text-xs font-medium text-ink-800">
                Store URL
              </span>
              <input
                required
                type="url"
                value={storeUrl}
                onChange={(e) => setStoreUrl(e.target.value)}
                placeholder="https://example.com"
                className="mt-1 w-full px-3 py-2 rounded-md border border-ink-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-ink-900/10"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-ink-800">
                Consumer Key
              </span>
              <input
                required
                value={consumerKey}
                onChange={(e) => setConsumerKey(e.target.value)}
                placeholder="ck_…"
                className="mt-1 w-full px-3 py-2 rounded-md border border-ink-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-ink-900/10"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-ink-800">
                Consumer Secret
              </span>
              <input
                required
                type="password"
                value={consumerSecret}
                onChange={(e) => setConsumerSecret(e.target.value)}
                placeholder="cs_…"
                className="mt-1 w-full px-3 py-2 rounded-md border border-ink-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-ink-900/10"
              />
            </label>
          </div>

          {submittingCreds && (
            <div className="rounded-md border border-ink-200 bg-ink-50 p-3 text-xs text-ink-800 space-y-1">
              <div>• Encrypting keys…</div>
              <div>• Registering 4 webhooks on your store…</div>
              <div>• Kicking off initial sync…</div>
            </div>
          )}
          <div className="flex justify-between gap-2">
            <button
              type="button"
              onClick={() => setStep(0)}
              disabled={submittingCreds}
              className="px-4 py-2 rounded-md border border-ink-200 text-sm"
            >
              Back
            </button>
            <button
              type="submit"
              disabled={submittingCreds}
              className="px-4 py-2 rounded-md bg-ink-900 text-white text-sm font-medium hover:bg-ink-800 disabled:opacity-60"
            >
              {submittingCreds ? "Connecting…" : "Connect"}
            </button>
          </div>
        </form>
      )}

      {step === 2 && connectResponse && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-6 space-y-4">
          <div>
            <h2 className="font-semibold text-emerald-900 text-lg">
              🎉 You're connected!
            </h2>
            <p className="text-sm text-emerald-900/80 mt-1">
              {connectResponse.tenant_id} is now wired up to{" "}
              <span className="font-mono">{connectResponse.store_url}</span>.
            </p>
          </div>
          <ul className="text-sm text-emerald-900 space-y-1 list-disc list-inside">
            <li>
              {connectResponse.webhook_ids.length} webhooks registered (IDs:{" "}
              <span className="font-mono text-xs">
                {connectResponse.webhook_ids.join(", ")}
              </span>
              )
            </li>
            <li>Initial sync is running in the background.</li>
            <li>
              Go to your WooCommerce admin and create or edit a product — you'll
              see it appear in the live event log within ~1 second.
            </li>
          </ul>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() =>
                navigate(
                  `/tenants/${encodeURIComponent(connectResponse.tenant_id)}`,
                )
              }
              className="px-4 py-2 rounded-md bg-ink-900 text-white text-sm font-medium hover:bg-ink-800"
            >
              View my products
            </button>
            <Link
              to="/"
              className="px-4 py-2 rounded-md border border-ink-200 text-sm"
            >
              Back to home
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
