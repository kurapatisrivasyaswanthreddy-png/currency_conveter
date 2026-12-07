import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { ConverterPage } from "./pages/ConverterPage";
import { ComparePage } from "./pages/ComparePage";
import { CountriesPage } from "./pages/CountriesPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ImportDutyPage } from "./pages/ImportDutyPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { TaxPage } from "./pages/TaxPage";
import { TransparencyPage } from "./pages/TransparencyPage";

// The analytics page pulls in the charting library, so it is loaded only when opened.
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage })));

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<ConverterPage />} />
          <Route
            path="analytics"
            element={
              <Suspense fallback={<p className="p-8 text-center text-sm text-slate-500">Loading analytics…</p>}>
                <AnalyticsPage />
              </Suspense>
            }
          />
          <Route path="countries" element={<CountriesPage />} />
          <Route path="tax" element={<TaxPage />} />
          <Route path="import-duty" element={<ImportDutyPage />} />
          <Route path="transparency" element={<TransparencyPage />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
