import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./App.css";

import AppLayout from "./components/AppLayout";
import { MeetingProvider } from "./context/MeetingContext";
import DashboardPage from "./pages/DashboardPage";
import UploadMeetingPage from "./pages/UploadMeetingPage";
import SummaryPage from "./pages/SummaryPage";
import TranscriptPage from "./pages/TranscriptPage";
import KeyPointsPage from "./pages/KeyPointsPage";
import DecisionsPage from "./pages/DecisionsPage";
import ActionItemsPage from "./pages/ActionItemsPage";
import SpeakerAnalyticsPage from "./pages/SpeakerAnalyticsPage";
import HistoryPage from "./pages/HistoryPage";
import DownloadReportPage from "./pages/DownloadReportPage";

function App() {
  return (
    <BrowserRouter>
      <MeetingProvider>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/upload" element={<UploadMeetingPage />} />
            <Route path="/summary" element={<SummaryPage />} />
            <Route path="/transcript" element={<TranscriptPage />} />
            <Route path="/key-points" element={<KeyPointsPage />} />
            <Route path="/decisions" element={<DecisionsPage />} />
            <Route path="/action-items" element={<ActionItemsPage />} />
            <Route path="/speaker-analytics" element={<SpeakerAnalyticsPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/download" element={<DownloadReportPage />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Route>
        </Routes>
      </MeetingProvider>
    </BrowserRouter>
  );
}

export default App;