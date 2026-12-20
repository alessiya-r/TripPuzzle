import { Route, Routes } from 'react-router-dom'

import HomePage from './pages/HomePage'
import PlanPage from './pages/PlanPage'
import TripPage from './pages/TripPage'

function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/plan" element={<PlanPage />} />
      <Route path="/trips/:id" element={<TripPage />} />
      <Route path="*" element={<HomePage />} />
    </Routes>
  )
}

export default App
