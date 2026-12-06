import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  FileBarChart2,
  FileText,
  FileUp,
  GraduationCap,
  School,
  ShieldCheck,
  UserCog,
  Users,
  Wallet,
} from 'lucide-react'

import { BrandLogo } from '../components/BrandLogo'
import './WelcomePage.css'

const PAGE_TITLE = 'EduSphere | Manage Your School from Enrolment to Report Cards'
const PAGE_DESCRIPTION =
  'Register students, assign teachers, record scores, and generate report sheets from one secure school workspace with EduSphere.'

const features = [
  {
    icon: Users,
    title: 'Student registration',
    description: 'Register students individually or prepare records in bulk with a guided import.',
  },
  {
    icon: UserCog,
    title: 'Teacher assignments',
    description: 'Assign teachers to subjects and classes so staff only work with their assigned students.',
  },
  {
    icon: ClipboardCheck,
    title: 'Score entry',
    description: 'Subject teachers enter assessment scores while the result workflow controls review and approval.',
  },
  {
    icon: BookOpenCheck,
    title: 'Form master reports',
    description: 'Assigned class teachers can review class-level result information in the report centre.',
  },
  {
    icon: FileText,
    title: 'PDF report sheets',
    description: 'Generate printable PDF reports for one student or for an entire class and term.',
  },
  {
    icon: GraduationCap,
    title: 'Student results portal',
    description: 'Students sign in with the details issued by their school to view their own results.',
  },
  {
    icon: Wallet,
    title: 'School subscriptions',
    description: 'Super Admins activate and renew school plans, then monitor plan limits and usage.',
  },
  {
    icon: ShieldCheck,
    title: 'Separate school workspaces',
    description: 'School records are scoped to the selected school with server-side access checks.',
  },
]

const steps = [
  {
    title: 'Register the school',
    description:
      'The Super Admin records the school details and creates the initial school administrator account.',
  },
  {
    title: 'Activate the plan',
    description:
      'The Super Admin activates the school and its subscription so the workspace is ready for use.',
  },
  {
    title: 'Set up and start managing',
    description:
      'The school configures sessions, classes, subjects, teachers, and students before recording scores and generating reports.',
  },
]

const previewStudents = [
  { name: 'Amara Okafor', className: 'JSS 2A', subject: 'English', score: '88%' },
  { name: 'Chidi Balogun', className: 'JSS 2A', subject: 'Mathematics', score: '94%' },
  { name: 'Zainab Musa', className: 'JSS 2A', subject: 'Science', score: '91%' },
]

function useLandingMetadata() {
  useEffect(() => {
    const previousTitle = document.title
    let descriptionMeta = document.querySelector('meta[name="description"]')
    const createdMeta = !descriptionMeta
    const previousDescription = descriptionMeta?.getAttribute('content') ?? ''

    if (!descriptionMeta) {
      descriptionMeta = document.createElement('meta')
      descriptionMeta.setAttribute('name', 'description')
      document.head.appendChild(descriptionMeta)
    }

    document.title = PAGE_TITLE
    descriptionMeta.setAttribute('content', PAGE_DESCRIPTION)

    return () => {
      document.title = previousTitle
      if (createdMeta) {
        descriptionMeta.remove()
      } else {
        descriptionMeta.setAttribute('content', previousDescription)
      }
    }
  }, [])
}

function useRevealOnScroll() {
  const rootRef = useRef(null)

  useEffect(() => {
    const root = rootRef.current
    if (
      !root ||
      typeof IntersectionObserver === 'undefined' ||
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    ) {
      return undefined
    }

    const cards = Array.from(root.querySelectorAll('[data-reveal]'))
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return
          entry.target.classList.add('landing-reveal-visible')
          observer.unobserve(entry.target)
        })
      },
      { threshold: 0.12, rootMargin: '0px 0px -32px 0px' },
    )

    root.classList.add('landing-motion-ready')
    cards.forEach((card) => observer.observe(card))

    return () => {
      observer.disconnect()
      root.classList.remove('landing-motion-ready')
    }
  }, [])

  return rootRef
}

function DashboardPreview() {
  return (
    <div className="landing-preview-frame" aria-label="Example school dashboard with fictional records">
      <div className="landing-preview-window">
        <div className="landing-preview-topbar" aria-hidden="true">
          <span className="landing-preview-dot" />
          <span className="landing-preview-dot" />
          <span className="landing-preview-dot" />
          <span className="landing-preview-url">edusphere.example/school</span>
        </div>
        <div className="landing-preview-body">
          <div className="landing-preview-heading">
            <div>
              <h2>Greenfield Secondary</h2>
              <p>Term 2 overview</p>
            </div>
            <span className="landing-sample-badge">Sample data</span>
          </div>

          <div className="landing-preview-stats">
            <div className="landing-preview-stat">
              <p>Students</p>
              <strong>842</strong>
            </div>
            <div className="landing-preview-stat">
              <p>Teachers</p>
              <strong>48</strong>
            </div>
            <div className="landing-preview-stat">
              <p>Attendance</p>
              <strong>96.4%</strong>
            </div>
          </div>

          <div className="landing-preview-table-wrap">
            <table className="landing-preview-table">
              <thead>
                <tr>
                  <th scope="col">Student</th>
                  <th scope="col">Class</th>
                  <th scope="col">Subject</th>
                  <th scope="col">Score</th>
                </tr>
              </thead>
              <tbody>
                {previewStudents.map((student) => (
                  <tr key={student.name}>
                    <td>{student.name}</td>
                    <td>{student.className}</td>
                    <td>{student.subject}</td>
                    <td className="landing-score">{student.score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}

export function WelcomePage() {
  useLandingMetadata()
  const revealRootRef = useRevealOnScroll()

  return (
    <div className="landing-page">
      <a className="landing-skip-link" href="#landing-main">
        Skip to main content
      </a>

      <header className="landing-header">
        <div className="landing-shell landing-header-inner">
          <Link className="landing-brand-link" to="/" aria-label="EduSphere home">
            <BrandLogo tone="dark" />
          </Link>
          <nav className="landing-nav" aria-label="Landing page navigation">
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
            <Link to="/login">Staff Sign In</Link>
            <Link className="landing-nav-portal" to="/student-portal/login">
              Student Results
            </Link>
          </nav>
        </div>
      </header>

      <main id="landing-main">
        <section className="landing-hero" aria-labelledby="landing-hero-title">
          <div className="landing-shell landing-hero-inner">
            <div className="landing-hero-copy">
              <span className="landing-eyebrow">
                <span className="landing-eyebrow-dot" aria-hidden="true" />
                Built for secondary schools
              </span>
              <h1 id="landing-hero-title">
                From enrolment to report cards, manage your school in one place.
              </h1>
              <p className="landing-hero-lede">
                Register students, assign teachers, record scores, and generate report sheets from
                one school workspace.
              </p>
              <div className="landing-hero-actions">
                <Link className="landing-button landing-button--primary" to="/modules/schools">
                  Register Your School
                  <ArrowRight size={17} aria-hidden="true" />
                </Link>
                <Link className="landing-button landing-button--secondary" to="/student-portal/login">
                  Check My Results
                </Link>
              </div>
              <p className="landing-hero-note">
                <span>
                  <CheckCircle2 size={15} aria-hidden="true" />
                  Separate workspace for each school
                </span>
                <span>
                  <CheckCircle2 size={15} aria-hidden="true" />
                  Role-based staff access
                </span>
              </p>
            </div>
            <DashboardPreview />
          </div>
        </section>

        <div ref={revealRootRef}>
          <section className="landing-section" id="features" aria-labelledby="landing-features-title">
            <div className="landing-shell">
              <div className="landing-section-heading">
                <p className="landing-kicker">Features</p>
                <h2 id="landing-features-title">The daily work of your school, connected.</h2>
                <p>
                  Give administrators and teachers a clear path from student records to approved
                  results and printable reports.
                </p>
              </div>

              <div className="landing-feature-grid">
                {features.map((feature, index) => {
                  const Icon = feature.icon
                  return (
                    <article
                      className="landing-feature-card"
                      data-reveal
                      key={feature.title}
                      style={{ '--reveal-delay': `${Math.min(index, 4) * 55}ms` }}
                    >
                      <span className="landing-feature-icon" aria-hidden="true">
                        <Icon size={21} />
                      </span>
                      <h3>{feature.title}</h3>
                      <p>{feature.description}</p>
                    </article>
                  )
                })}
              </div>
            </div>
          </section>

          <section className="landing-section landing-how" id="how-it-works" aria-labelledby="landing-how-title">
            <div className="landing-shell">
              <div className="landing-section-heading">
                <p className="landing-kicker">How it works</p>
                <h2 id="landing-how-title">Three steps to a ready school workspace.</h2>
                <p>
                  Onboarding is managed by the platform Super Admin before your school starts
                  entering academic records.
                </p>
              </div>

              <ol className="landing-steps">
                {steps.map((step, index) => (
                  <li className="landing-step" data-reveal key={step.title} style={{ '--reveal-delay': `${index * 80}ms` }}>
                    <span className="landing-step-number" aria-hidden="true">
                      {index + 1}
                    </span>
                    <h3>{step.title}</h3>
                    <p>{step.description}</p>
                  </li>
                ))}
              </ol>
            </div>
          </section>
        </div>

        <section className="landing-cta-wrap" aria-labelledby="landing-cta-title">
          <div className="landing-shell">
            <div className="landing-cta-panel" data-reveal>
              <div className="landing-cta-copy">
                <h2 id="landing-cta-title">Ready to bring your school records together?</h2>
                <p>
                  Register the school through the existing school setup workspace, then let the
                  Super Admin activate the plan before configuration begins.
                </p>
              </div>
              <Link className="landing-button landing-button--primary" to="/modules/schools">
                Register Your School
                <ArrowRight size={17} aria-hidden="true" />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-shell landing-footer-inner">
          <p>EduSphere · Multi-school secondary school management</p>
          <nav aria-label="Footer navigation">
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
            <Link to="/login">Staff Sign In</Link>
            <Link to="/student-portal/login">Student Results</Link>
          </nav>
        </div>
      </footer>
    </div>
  )
}
