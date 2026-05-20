import { Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import OnboardPage from "./pages/OnboardPage";
import TenantDetailPage from "./pages/TenantDetailPage";
import TenantsPage from "./pages/TenantsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<TenantsPage />} />
        <Route path="/onboard" element={<OnboardPage />} />
        <Route path="/tenants/:tenantId" element={<TenantDetailPage />} />
        <Route
          path="*"
          element={
            <div className="text-center py-20 text-ink-600">
              Page not found.
            </div>
          }
        />
      </Route>
    </Routes>
  );
}
