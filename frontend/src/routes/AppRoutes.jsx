import { Route, Routes } from 'react-router-dom'

import { AppLayout } from '../layouts/AppLayout'
import { AcademicsPage } from '../pages/AcademicsPage'
import { AccountPage } from '../pages/AccountPage'
import { AttendancePage } from '../pages/AttendancePage'
import { TeachersPage } from '../pages/TeachersPage'
import { DashboardPage } from '../pages/DashboardPage'
import { FeesPage } from '../pages/FeesPage'
import { GradingSettingsPage } from '../pages/GradingSettingsPage'
import { PaymentsPage } from '../pages/PaymentsPage'
import { SchoolSettingsPage } from '../pages/SchoolSettingsPage'
import { LoginPage } from '../pages/LoginPage'
import { StudentPortalLoginPage } from '../pages/StudentPortalLoginPage'
import { StudentPortalPage } from '../pages/StudentPortalPage'
import { ComingSoonPage } from '../pages/ComingSoonPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { OverviewPage } from '../pages/OverviewPage'
import { ReportVerificationPage } from '../pages/ReportVerificationPage'
import { ReportsPage } from '../pages/ReportsPage'
import { ResultsPage } from '../pages/ResultsPage'
import { RoadmapPage } from '../pages/RoadmapPage'
import { SchoolsPage } from '../pages/SchoolsPage'
import { StudentsBulkImportPage } from '../pages/StudentsBulkImportPage'
import { StudentsPage } from '../pages/StudentsPage'
import { SystemStatusPage } from '../pages/SystemStatusPage'
import { TeacherHomePage } from '../pages/TeacherHomePage'
import { WelcomePage } from '../pages/WelcomePage'
import { ProtectedRoute } from './ProtectedRoute'
import { PublicOnlyRoute } from './PublicOnlyRoute'

export function AppRoutes() {
  return (
    <Routes>
      <Route index element={<WelcomePage />} />
      <Route path="welcome" element={<WelcomePage />} />
      <Route path="student-portal/login" element={<StudentPortalLoginPage />} />
      <Route path="student-portal" element={<StudentPortalPage />} />
      <Route path="verify/:reference" element={<ReportVerificationPage />} />
      <Route element={<PublicOnlyRoute />}>
        <Route path="login" element={<LoginPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route path="overview" element={<OverviewPage />} />
          <Route path="teacher" element={<TeacherHomePage />} />
          <Route path="account" element={<AccountPage />} />
          <Route path="system-status" element={<SystemStatusPage />} />
          <Route path="roadmap" element={<RoadmapPage />} />
          <Route path="modules/schools" element={<SchoolsPage />} />
          <Route path="modules/academics" element={<AcademicsPage />} />
          <Route path="modules/teachers" element={<TeachersPage />} />
          <Route path="modules/students" element={<StudentsPage />} />
          <Route path="modules/students/bulk-import" element={<StudentsBulkImportPage />} />
          <Route path="modules/results" element={<ResultsPage />} />
          <Route path="modules/grading" element={<GradingSettingsPage />} />
          <Route path="modules/reports" element={<ReportsPage />} />
          <Route path="modules/attendance" element={<AttendancePage />} />
          <Route path="modules/fees" element={<FeesPage />} />
          <Route path="modules/dashboard" element={<DashboardPage />} />
          <Route path="modules/payments" element={<PaymentsPage />} />
          <Route path="modules/settings" element={<SchoolSettingsPage />} />
          <Route path="modules/:moduleId" element={<ComingSoonPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
