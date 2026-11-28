import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { useAuth } from "./hooks/useAuth";
import { LiveProvider } from "./hooks/useLive";
import Login from "./pages/Login";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const LiveMap = lazy(() => import("./pages/LiveMap"));
const Dispatch = lazy(() => import("./pages/Dispatch"));
const Loads = lazy(() => import("./pages/Loads"));
const Drivers = lazy(() => import("./pages/Drivers"));
const Fleet = lazy(() => import("./pages/Fleet"));
const Maintenance = lazy(() => import("./pages/Maintenance"));
const FuelPage = lazy(() => import("./pages/Fuel"));
const Incidents = lazy(() => import("./pages/Incidents"));
const Copilot = lazy(() => import("./pages/Copilot"));
const RoutePlanner = lazy(() => import("./pages/RoutePlanner"));
const Reports = lazy(() => import("./pages/Reports"));
const Admin = lazy(() => import("./pages/Admin"));

export default function App() {
  const { user } = useAuth();
  if (!user) return <Login />;
  return (
    <LiveProvider>
      <Suspense fallback={<Loading />}>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="live" element={<LiveMap />} />
            <Route path="dispatch" element={<Dispatch />} />
            <Route path="loads" element={<Loads />} />
            <Route path="drivers" element={<Drivers />} />
            <Route path="fleet" element={<Fleet />} />
            <Route path="maintenance" element={<Maintenance />} />
            <Route path="fuel" element={<FuelPage />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="copilot" element={<Copilot />} />
            <Route path="routes" element={<RoutePlanner />} />
            <Route path="reports" element={<Reports />} />
            <Route path="admin" element={user.role === "admin" ? <Admin /> : <Navigate to="/" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </LiveProvider>
  );
}
