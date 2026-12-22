import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import { AppShell } from './components/AppShell';
import { AppProvider } from './context/AppContext';
import { AssistantPage } from './pages/AssistantPage';
import { CatsPage } from './pages/CatsPage';
import { FoodsPage } from './pages/FoodsPage';
import { PlansPage } from './pages/PlansPage';
import { VetReportPage } from './pages/VetReportPage';

export function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<Navigate to="/cats" replace />} />
            <Route path="/cats" element={<CatsPage />} />
            <Route path="/cats/:catId/report" element={<VetReportPage />} />
            <Route path="/foods" element={<FoodsPage />} />
            <Route path="/plans" element={<PlansPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;
