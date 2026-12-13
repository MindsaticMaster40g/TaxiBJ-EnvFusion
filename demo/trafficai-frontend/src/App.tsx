import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import PhotoAnalysis from "./pages/PhotoAnalysis";
import VideoAnalysis from "./pages/VideoAnalysis";
import Forecast from "./pages/Forecast";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/photo" element={<PhotoAnalysis />} />
        <Route path="/video" element={<VideoAnalysis />} />
        <Route path="/forecast" element={<Forecast />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
