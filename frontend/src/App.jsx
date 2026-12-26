import { useEffect, useState } from 'react'
import axios from 'axios'
import './App.css'

const API = '/api/backup'

function App() {
  const [ec2, setEc2] = useState([])
  const [s3, setS3] = useState([])
  const [rds, setRds] = useState([])
  const [plans, setPlans] = useState([])
  const [points, setPoints] = useState([])
  const [jobs, setJobs] = useState([])
  const [restores, setRestores] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadDashboard() {
    setLoading(true)
    setError('')

    try {
      const results = await Promise.all([
        axios.get(`${API}/resources/ec2`),
        axios.get(`${API}/resources/s3`),
        axios.get(`${API}/resources/rds`),
        axios.get(`${API}/plans?region=us-east-2`),
        axios.get(`${API}/recovery-points?region=us-east-2`),
        axios.get(`${API}/jobs?region=us-east-2`),
        axios.get(`${API}/restore/jobs?region=us-east-2`)
      ])

      const [e, s, db, p, r, j, rs] = results

      setEc2(e.data.instances || [])
      setS3(s.data.buckets || [])
      setRds(db.data.databases || [])
      setPlans(p.data.plans || [])
      setPoints(r.data.recovery_points || [])
      setJobs(j.data.jobs || [])
      setRestores(rs.data.jobs || [])
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
  }, [])

  function Status({ value }) {
    const status = (value || 'UNKNOWN').toUpperCase()
    return <span className={`badge ${status.toLowerCase()}`}>{status}</span>
  }

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <h2>☁ CloudGuard</h2>
        <p>BACKUP MANAGEMENT</p>
        <a className="active">Dashboard</a>
        <a>EC2 Resources</a>
        <a>S3 Storage</a>
        <a>RDS Databases</a>
        <a>Backup Plans</a>
        <a>Recovery History</a>
      </aside>

      <main className="main">
        <header>
          <div>
            <h1>CloudGuard Dashboard</h1>
            <p>Automated Cloud Backup & Recovery Platform</p>
          </div>
          <button onClick={loadDashboard} disabled={loading}>
            {loading ? 'Refreshing...' : '↻ Refresh'}
          </button>
        </header>

        {error && <div className="error">API Error: {error}</div>}

        <section className="cards">
          <div className="card">
            <h3>EC2 Instances</h3>
            <strong>{ec2.length}</strong>
          </div>
          <div className="card">
            <h3>RDS Databases</h3>
            <strong>{rds.length}</strong>
          </div>
          <div className="card">
            <h3>S3 Buckets</h3>
            <strong>{s3.length}</strong>
          </div>
          <div className="card">
            <h3>Backup Plans</h3>
            <strong>{plans.length}</strong>
          </div>
          <div className="card">
            <h3>Recovery Points</h3>
            <strong>{points.length}</strong>
          </div>
        </section>

        <section className="panel">
          <h2>EC2 Resources</h2>
          {ec2.map((item, i) => (
            <div className="row" key={i}>
              {item.instance_id || item.InstanceId || item.name || 'EC2 Instance'}
              <span>{item.state || item.State || 'Available'}</span>
            </div>
          ))}
        </section>

        <section className="panel">
          <h2>RDS Databases</h2>
          {rds.length === 0 ? (
            <p>No RDS databases found in us-east-2.</p>
          ) : (
            rds.map((db, i) => (
              <div className="row" key={i}>
                <div>
                  <strong>{db.identifier || db.DBInstanceIdentifier}</strong>
                  <small>{db.engine || db.Engine} | {db.instance_class || db.DBInstanceClass}</small>
                </div>
                <Status value={db.status || db.DBInstanceStatus} />
              </div>
            ))
          )}
        </section>

        <section className="panel">
          <h2>S3 Buckets</h2>
          {s3.map((item, i) => (
            <div className="row" key={i}>
              {item.name || item.Name || 'S3 Bucket'}
              <span>{item.versioning || item.Versioning || 'Available'}</span>
            </div>
          ))}
        </section>

        <section className="panel">
          <h2>Backup Plans</h2>
          {plans.map((plan, i) => (
            <div className="row" key={i}>
              <div>
                <strong>{plan.name}</strong>
                <small>{plan.id}</small>
              </div>
              <Status value="ACTIVE" />
            </div>
          ))}
        </section>

        <section className="panel">
          <h2>Recovery Points</h2>
          {points.map((point, i) => (
            <div className="row" key={i}>
              <div>
                <strong>{point.resource_type}</strong>
                <small>{point.resource_arn}</small>
              </div>
              <Status value={point.status} />
            </div>
          ))}
        </section>

        <section className="panel">
          <h2>Backup Jobs</h2>
          {jobs.map((job, i) => (
            <div className="row" key={i}>
              {job.backup_job_id || job.BackupJobId || job.job_id || 'Backup Job'}
              <Status value={job.state || job.State || job.status} />
            </div>
          ))}
        </section>

        <section className="panel">
          <h2>Restore History</h2>
          {restores.map((job, i) => (
            <div className="row" key={i}>
              <div>
                <strong>{job.resource_type} Restore</strong>
                <small>{job.restore_job_id}</small>
              </div>
              <Status value={job.status} />
            </div>
          ))}
        </section>
      </main>
    </div>
  )
}

export default App