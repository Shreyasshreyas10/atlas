import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { CollegePage } from './pages/CollegePage'
import { DatasetPage } from './pages/DatasetPage'
import { HomePage } from './pages/HomePage'
import { SettingsPage } from './pages/SettingsPage'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/datasets/:id" element={<DatasetPage />} />
        <Route path="/college" element={<CollegePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
