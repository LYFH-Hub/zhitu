param(
    [switch]$TestDatabase
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$database = if ($TestDatabase) { "interview_test" } else { "interview" }

Push-Location $root
try {
    $container = (docker compose ps -q postgres).Trim()
    if (-not $container) { throw "PostgreSQL is not running. Run docker compose up -d first." }

    $sql = @'
\pset pager off
SELECT
  COUNT(*) AS users
FROM users;

SELECT
  COUNT(*) FILTER (WHERE status <> 'CREATED') AS started_interviews,
  COUNT(*) FILTER (WHERE status = 'FINISHED') AS completed_interviews,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE status = 'FINISHED')
    / NULLIF(COUNT(*) FILTER (WHERE status <> 'CREATED'), 0),
    1
  ) AS completion_rate_percent,
  ROUND(AVG(EXTRACT(EPOCH FROM (completed_at - started_at)) / 60)::numeric, 1)
    AS average_duration_minutes,
  ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY first_token_ms)::numeric, 0)
    AS p95_first_token_ms
FROM interview_sessions;

SELECT
  ROUND(AVG(rating)::numeric, 2) AS average_feedback_rating,
  COUNT(*) AS interview_feedback_count
FROM interview_feedbacks;

SELECT issue_type, COUNT(*) AS reports
FROM question_feedbacks
GROUP BY issue_type
ORDER BY reports DESC, issue_type;

SELECT
  COUNT(*) FILTER (WHERE status = 'SUCCEEDED') AS resume_jobs_succeeded,
  COUNT(*) FILTER (WHERE attempts > 1) AS resume_jobs_retried,
  COUNT(*) FILTER (WHERE status = 'FAILED') AS resume_jobs_failed
FROM resume_processing_jobs;
'@
    Write-Host "Anonymous aggregate usage report ($database)"
    $sql | docker exec -i $container psql -U interview -d $database -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw "Usage report query failed." }
} finally {
    Pop-Location
}
