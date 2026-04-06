import { Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import DashboardPage from "./pages/DashboardPage";
import LeadsPage from "./pages/LeadsPage";
import ScraperPage from "./pages/ScraperPage";
import SettingsPage from "./pages/SettingsPage";
import TradesPage from "./pages/TradesPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<DashboardPage />} />
        <Route path="leads" element={<LeadsPage />} />
        <Route path="trades" element={<TradesPage />} />
        <Route path="scraper" element={<ScraperPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
