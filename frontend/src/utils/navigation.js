import {
  Activity,
  BarChart3,
  Building2,
  CalendarDays,
  ClipboardCheck,
  FileBarChart2,
  GraduationCap,
  LayoutDashboard,
  Milestone,
  Receipt,
  School,
  Settings2,
  UserCog,
  Users,
  Wallet,
} from 'lucide-react'

export const CURRENT_BACKEND_PHASE = 21
export const NEXT_BACKEND_PHASE = 21

export const primaryNavigation = [
  { name: 'Overview', to: '/overview', icon: LayoutDashboard, end: true },
  { name: 'System status', to: '/system-status', icon: Activity },
  { name: 'Roadmap', to: '/roadmap', icon: Milestone },
]

export const moduleNavigation = [
  {
    id: 'schools',
    name: 'Schools',
    phase: 5,
    available: true,
    icon: Building2,
    description: 'Register schools, manage school status, and work in platform/tenant context.',
  },
  {
    id: 'academics',
    name: 'Academic setup',
    phase: 7,
    available: true,
    icon: CalendarDays,
    description: 'Configure sessions, terms, class levels, arms, and subjects.',
  },
  {
    id: 'teachers',
    name: 'Teachers',
    phase: 9,
    available: true,
    icon: UserCog,
    description: 'Manage teacher profiles and subject assignments.',
  },
  {
    id: 'students',
    name: 'Students',
    phase: 10,
    available: true,
    icon: Users,
    description: 'Manage student profiles, guardians, and enrollment history.',
  },
  {
    id: 'results',
    name: 'Results',
    phase: 12,
    available: true,
    icon: ClipboardCheck,
    description: 'Manage assessment components, scores, calculations, and result workflow.',
  },
  {
    id: 'grading',
    name: 'Grading settings',
    phase: 21,
    available: true,
    icon: Settings2,
    description: 'Configure assessment components, grade bands, and remark templates by school section.',
  },
  {
    id: 'reports',
    name: 'Reports',
    phase: 16,
    available: true,
    icon: FileBarChart2,
    description: 'Generate, filter, preview, and download school-branded report PDFs.',
  },
  {
    id: 'attendance',
    name: 'Attendance',
    phase: 17,
    available: true,
    icon: CalendarDays,
    description: 'Record daily attendance and review summaries for the selected school.',
  },
  {
    id: 'fees',
    name: 'Fees',
    phase: 18,
    available: true,
    icon: Wallet,
    description: 'Manage fee categories, structures, allocations, and student fee assignments.',
  },
  {
    id: 'dashboard',
    name: 'Dashboard',
    phase: 19,
    available: true,
    icon: BarChart3,
    description: 'School-scoped statistics, attendance, finance, results, and report trends.',
  },
  {
    id: 'payments',
    name: 'Payments',
    phase: 18,
    available: true,
    icon: Receipt,
    description: 'Record fee payments and download printable receipts.',
  },
  {
    id: 'settings',
    name: 'School settings',
    phase: 6,
    available: true,
    icon: Settings2,
    description: 'Configure pass mark and report-card display preferences.',
  },
]

export const roadmapPhases = [
  {
    phase: 1,
    title: 'Project foundation',
    description: 'React, FastAPI, Tailwind, database configuration, health checks, and documentation.',
    status: 'completed',
  },
  {
    phase: 2,
    title: 'Database architecture',
    description: 'Core models, relationships, constraints, and Alembic migrations.',
    status: 'completed',
  },
  {
    phase: 3,
    title: 'Authentication',
    description: 'Secure login, Argon2 hashing, JWT sessions, and role-based access control.',
    status: 'completed',
  },
  {
    phase: 4,
    title: 'Multi-tenancy',
    description: 'School context resolution, tenant isolation, and cross-school security tests.',
    status: 'completed',
  },
  {
    phase: 5,
    title: 'Platform administration',
    description: 'School registration, activation, suspension, and platform statistics.',
    status: 'completed',
  },
  {
    phase: 6,
    title: 'School settings',
    description: 'School branding, contact information, and configurable academic settings.',
    status: 'completed',
  },
  {
    phase: 7,
    title: 'Sessions and terms',
    description: 'Academic sessions, terms, and active period management.',
    status: 'completed',
  },
  {
    phase: 8,
    title: 'Classes and subjects',
    description: 'Class levels, arms, subjects, and assignment structures.',
    status: 'completed',
  },
  {
    phase: 9,
    title: 'Teachers',
    description: 'Teacher profiles, subject assignments, and class responsibilities.',
    status: 'completed',
  },
  {
    phase: 10,
    title: 'Students',
    description: 'Student registration, profiles, guardians, and admission records.',
    status: 'completed',
  },
  {
    phase: 11,
    title: 'Enrollment',
    description: 'Session enrollment, promotion, transfers, and academic history.',
    status: 'completed',
  },
  {
    phase: 12,
    title: 'Result entry',
    description: 'Continuous assessment and examination score entry with validation.',
    status: 'completed',
  },
  {
    phase: 13,
    title: 'Result calculations',
    description: 'Grades, totals, averages, class positions, and configurable grading.',
    status: 'completed',
  },
  {
    phase: 14,
    title: 'Result approval',
    description: 'Draft, submitted, verified, approved, and published workflows.',
    status: 'completed',
  },
  {
    phase: 15,
    title: 'PDF generation',
    description: 'School-branded individual report cards and bulk class result PDFs.',
    status: 'completed',
  },
  {
    phase: 16,
    title: 'Report centre',
    description: 'Filtering, previewing, printing, and downloading generated reports.',
    status: 'completed',
  },
  {
    phase: 17,
    title: 'Attendance',
    description: 'Daily attendance entry, summaries, and report-card statistics.',
    status: 'completed',
  },
  {
    phase: 18,
    title: 'Fees',
    description: 'Fee categories, structures, payments, balances, and receipts.',
    status: 'completed',
  },
  {
    phase: 19,
    title: 'Dashboards',
    description: 'School-scoped statistics, trends, and performance charts.',
    status: 'completed',
  },
  {
    phase: 20,
    title: 'Testing',
    description: 'Functional, integration, tenant-isolation, and security test coverage.',
    status: 'completed',
  },
  {
    phase: 21,
    title: 'Deployment',
    description: 'Production configuration, database migrations, and release readiness.',
    status: 'completed',
  },
]

export const moduleIcons = {
  schools: School,
  academics: GraduationCap,
  teachers: UserCog,
  students: Users,
  results: ClipboardCheck,
  grading: Settings2,
  reports: FileBarChart2,
  fees: Wallet,
  dashboard: BarChart3,
  payments: Receipt,
  settings: Settings2,
}

export function getPageLabel(pathname) {
  if (pathname === '/teacher') {
    return 'Teacher home'
  }
  if (pathname === '/account') {
    return 'Account'
  }

  const fixedPage = [...primaryNavigation].find((item) =>
    item.end ? pathname === item.to : pathname.startsWith(item.to),
  )

  if (fixedPage) {
    return fixedPage.name
  }

  const moduleMatch = pathname.match(/^\/modules\/([^/]+)$/)
  if (moduleMatch) {
    return moduleNavigation.find((item) => item.id === moduleMatch[1])?.name ?? 'Module'
  }

  return 'Page not found'
}
