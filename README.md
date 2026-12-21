# SMUCT IQ

**AI-powered university examinations and assessment**

SMUCT IQ is a university examination platform with a FastAPI backend and a
Flet desktop client. It brings course and question-bank management, AI-assisted
question generation, scheduled examinations, student attempts, grading, and
results into one application.

## Capabilities

### Backend

- **Authentication and accounts:** registration, email verification, login,
  access and refresh tokens, session revocation, profile updates, and password
  change/reset. Public registration supports student and teacher roles only.
- **Courses and question bank:** teacher-owned course management and
  course-enrollment records. The question bank supports search, filtering,
  editing, approval, archiving, and deletion. Questions support multiple-choice,
  true/false, and short-answer formats.
- **AI question generation:** create questions from topics, text, existing
  questions, and PDF, DOCX, TXT, or image uploads. Configure question count,
  type, difficulty, educational level, language, marks, and MCQ option count.
  Generated items include the question, answer, explanation, topic,
  difficulty, marks, and question type.
- **Exam management:** create exams, assign questions, configure availability
  and instructions, set duration and marks, and publish, close, archive, or
  schedule exams.
- **Student exam workflows:** discover exams, start attempts, save answers,
  navigate between questions, view remaining time, submit attempts, and handle
  timeouts. Attempt snapshots preserve the exam content presented to the
  student.
- **Results and monitoring:** calculate objective-question scores, keep
  manually graded responses pending, control result release, monitor
  participation, review analytics, adjust marks with an audit trail, and export
  results to CSV.
- **Dashboards and performance:** teacher activity and exam summaries, student
  results and history, and topic-level performance.

### Flet client

- Authentication screens and role-based teacher/student dashboards.
- Teacher workspaces for searchable course and question management, manual and
  AI question creation with generation history, configurable exam scheduling,
  participant and attempt monitoring, audited result adjustments, student
  attempt history, analytics, and CSV export.
- Student screens for dashboard activity, searchable available/upcoming/completed
  exams, instructions, resumable timed attempts with saved-answer recovery,
  released result reviews, and course/topic performance history.
- Shared API services for authentication, courses, dashboards, exams,
  question banks, generation, and results. Desktop file selection supports
  PDF, DOCX, TXT, and common image formats for question generation.

## Technology

| Area | Technologies |
| --- | --- |
| Runtime | Python 3.14+ |
| API | FastAPI, Pydantic |
| Database | PostgreSQL, SQLModel, SQLAlchemy, Alembic |
| Authentication | PyJWT, Argon2 password hashing |
| AI question generation | LangChain, Google Gemini |
| File storage | ImageKit |
| Desktop client and HTTP | Flet, HTTPX |
| Development tools | uv, pytest, Ruff |

## Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── ai/           # Gemini integration and question generation
│   │   ├── api/v1/       # Versioned FastAPI routers
│   │   ├── core/         # Settings, security, and dependencies
│   │   ├── database/     # Engine, sessions, and health checks
│   │   ├── models/       # SQLModel database entities
│   │   ├── schemas/      # API request and response models
│   │   └── services/     # Application and business logic
│   ├── migrations/       # Alembic environment and schema revisions
│   └── tests/            # Backend tests
├── docs/                 # Project documentation and API reference
├── frontend/
│   ├── components/       # Shared Flet components
│   ├── pages/
│   │   ├── auth/         # Login and registration
│   │   ├── student/      # Student dashboard, exam, and result screens
│   │   └── teacher/      # Course, question, generation, and exam screens
│   └── services/         # HTTP client and backend API services
├── scripts/              # Development utilities, including role seeding
├── .env.example          # Environment variable template
├── alembic.ini           # Alembic configuration
├── pyproject.toml        # Dependencies and tool configuration
└── uv.lock               # Locked dependency versions
```

## Getting started

### Prerequisites

- Python 3.14 or newer
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL (a Neon PostgreSQL database is also suitable)
- Git
- Google Gemini and ImageKit credentials for their respective integrations

### 1. Get the code and install dependencies

```powershell
git clone https://github.com/CodeWizard-AB/SMUCT-IQ.git
Set-Location SMUCT-IQ
uv sync
```

### 2. Configure the environment

Create a local `.env` file from the template:

```powershell
Copy-Item .env.example .env
```

Configure the required database and token-signing values:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL |
| `JWT_SECRET_KEY` | Secret used to sign authentication tokens |

Use the PostgreSQL URL supplied by your database provider. The driver format is
`postgresql+psycopg://user:password@host:5432/database`; hosted databases may
require additional SSL parameters. Generate a unique `JWT_SECRET_KEY` for each
environment.

The following application settings can also be configured in `.env`:

| Variable | Purpose |
| --- | --- |
| `APP_NAME` | Application name displayed by the API |
| `APP_ENV` | Runtime environment, such as `development` |
| `DEBUG` | Debug-mode setting |
| `BACKEND_HOST` | Configured API host value |
| `BACKEND_PORT` | Configured API port value |
| `GOOGLE_API_KEY` | Google Gemini credential for AI question generation |
| `GEMINI_MODEL` | Gemini model identifier |
| `AI_TEMPERATURE` | AI generation creativity setting |
| `IMAGEKIT_PUBLIC_KEY` | ImageKit public key for file uploads |
| `IMAGEKIT_PRIVATE_KEY` | ImageKit private key for file uploads |
| `IMAGEKIT_URL_ENDPOINT` | ImageKit URL endpoint |
| `JWT_ALGORITHM` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token lifetime |
| `JWT_ISSUER` | JWT issuer claim |
| `JWT_AUDIENCE` | JWT audience claim |

AI and ImageKit credentials are needed only when using those integrations.
Keep `.env` and all credentials private; do not commit them.

The Flet client reads `API_URL` from the process environment. Set it in the
client's terminal to the API's base URL, as shown in the launch instructions.
Use Uvicorn's `--host` and `--port` arguments to control the server bind
address.

### 3. Create or update the database schema

Apply the committed Alembic migrations:

```powershell
uv run alembic upgrade head
```

Initialize the built-in roles required by the application:

```powershell
uv run python scripts/seed_roles.py
```

The role seeding command is safe to run more than once; existing roles are
skipped.

### 4. Start the API

```powershell
uv run uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://127.0.0.1:8000`.

- Interactive Swagger documentation: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health checks: `http://127.0.0.1:8000/health` and
  `http://127.0.0.1:8000/health/database`

### 5. Start the Flet client

In another terminal, set `API_URL` to the base URL where the API is listening:

```powershell
$env:API_URL = "http://127.0.0.1:8000"
uv run python -m frontend.main
```

The Flet client opens on the login screen and routes users to their role-based
workspace.

## API reference

Base URL: `http://127.0.0.1:8000`

The versioned API uses the `/api/v1` prefix. Protected endpoints require a
valid bearer access token unless the endpoint uses a refresh token or another
explicit credential. The generated OpenAPI documentation at `/docs` provides
request schemas, query parameters, response models, and authorization details.

### Health

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | API welcome response |
| `GET` | `/health` | Application health check |
| `GET` | `/health/database` | Database connectivity check |

### Authentication

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Register a student or teacher account |
| `POST` | `/api/v1/auth/verify-email` | Verify an email address |
| `POST` | `/api/v1/auth/login` | Authenticate and create a token session |
| `POST` | `/api/v1/auth/refresh` | Rotate or refresh access credentials |
| `POST` | `/api/v1/auth/logout` | Revoke a refresh-token session |
| `POST` | `/api/v1/auth/logout-all` | Revoke all sessions for the authenticated user |
| `GET` | `/api/v1/auth/me` | Get the authenticated user's account |
| `POST` | `/api/v1/auth/resend-verification` | Resend an email-verification message |
| `POST` | `/api/v1/auth/change-password` | Change the authenticated user's password |
| `POST` | `/api/v1/auth/forgot-password` | Request a password-reset message |
| `POST` | `/api/v1/auth/reset-password` | Set a new password with a reset token |
| `PATCH` | `/api/v1/users/me` | Update the authenticated user's profile |

### Course management

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/courses` | Create a course |
| `GET` | `/api/v1/courses` | List courses available to the authenticated teacher |
| `GET` | `/api/v1/courses/{course_id}` | Get course details |
| `PATCH` | `/api/v1/courses/{course_id}` | Update a course |
| `DELETE` | `/api/v1/courses/{course_id}` | Delete a course |

### Question bank

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/questions` | Create a question |
| `GET` | `/api/v1/questions` | List, search, and filter questions |
| `GET` | `/api/v1/questions/{question_id}` | Get question details |
| `PATCH` | `/api/v1/questions/{question_id}` | Update a question |
| `DELETE` | `/api/v1/questions/{question_id}` | Delete a question |
| `PATCH` | `/api/v1/questions/{question_id}/approve` | Approve a draft question |
| `PATCH` | `/api/v1/questions/{question_id}/archive` | Archive a question |
| `POST` | `/api/v1/questions/bulk-delete` | Delete multiple selected questions |

### AI question generation

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/generation/questions` | Generate questions from a topic, text, or existing questions |
| `POST` | `/api/v1/generation/questions/file` | Generate questions from uploaded files |
| `GET` | `/api/v1/generation/jobs` | List generation jobs |
| `GET` | `/api/v1/generation/jobs/{job_id}` | Get generation-job details and status |

### Exams

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/exams` | Create an exam |
| `GET` | `/api/v1/exams` | List exams managed by the authenticated teacher |
| `GET` | `/api/v1/exams/{exam_id}` | Get exam details |
| `PATCH` | `/api/v1/exams/{exam_id}` | Update an exam |
| `POST` | `/api/v1/exams/{exam_id}/publish` | Publish or schedule an exam |
| `POST` | `/api/v1/exams/{exam_id}/close` | Close an exam |
| `POST` | `/api/v1/exams/{exam_id}/archive` | Archive an exam |
| `POST` | `/api/v1/exams/{exam_id}/duplicate` | Duplicate an exam |
| `DELETE` | `/api/v1/exams/{exam_id}` | Delete an exam |
| `POST` | `/api/v1/exams/{exam_id}/questions` | Add a question to an exam |
| `PATCH` | `/api/v1/exams/{exam_id}/questions/{question_id}` | Update an exam question's marks or position |
| `DELETE` | `/api/v1/exams/{exam_id}/questions/{question_id}` | Remove a question from an exam |

### Online examination

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/exams/{exam_id}/attempts` | Start an exam attempt |
| `GET` | `/api/v1/attempts/{attempt_id}` | Get an attempt and its question snapshots |
| `PUT` | `/api/v1/attempts/{attempt_id}/answers/{question_id}` | Save or update an answer |
| `GET` | `/api/v1/attempts/{attempt_id}/answers` | List saved answers |
| `POST` | `/api/v1/attempts/{attempt_id}/submit` | Submit an attempt |

### Student dashboard and exam discovery

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/student/dashboard` | Get student dashboard statistics |
| `GET` | `/api/v1/student/dashboard/activity` | Get recent student activity |
| `GET` | `/api/v1/student/dashboard/upcoming-exams` | List upcoming exams for the dashboard |
| `GET` | `/api/v1/student/exams` | List exams available to the student |
| `GET` | `/api/v1/student/exams/{exam_id}` | Get exam information and instructions |
| `GET` | `/api/v1/student/exams/upcoming` | List upcoming exams |
| `GET` | `/api/v1/student/exams/completed` | List completed exams |

### Student results and performance

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/student/results` | List the student's results |
| `GET` | `/api/v1/student/results/{result_id}` | Get result details |
| `GET` | `/api/v1/attempts/{attempt_id}/result` | Get the result for an attempt |
| `GET` | `/api/v1/student/performance` | Get performance overview |
| `GET` | `/api/v1/student/performance/history` | Get exam-attempt history |
| `GET` | `/api/v1/student/performance/topics` | Get topic-level performance |

### Teacher dashboard and exam monitoring

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/teacher/dashboard` | Get teacher dashboard statistics |
| `GET` | `/api/v1/teacher/dashboard/activity` | Get recent teacher activity |
| `GET` | `/api/v1/teacher/dashboard/upcoming-exams` | List upcoming teacher exams |
| `GET` | `/api/v1/exams/{exam_id}/attempts` | List attempts for an exam |
| `GET` | `/api/v1/exams/{exam_id}/attempts/{attempt_id}` | Get an individual student attempt |
| `GET` | `/api/v1/exams/{exam_id}/participants` | List exam participants |
| `GET` | `/api/v1/exams/{exam_id}/statistics` | Get exam participation statistics |

### Teacher results and analytics

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/exams/{exam_id}/results` | List results for an exam |
| `GET` | `/api/v1/exams/{exam_id}/results/{student_id}` | Get a student's result for an exam |
| `GET` | `/api/v1/exams/{exam_id}/results/export` | Export exam results as CSV |
| `GET` | `/api/v1/exams/{exam_id}/analytics` | Get class and question-level analytics |
| `PATCH` | `/api/v1/results/{result_id}` | Adjust a result with an audit reason |

## Data model

The SQLModel entities cover:

- **Identity and authorization:** `User`, `UserProfile`, `Role`, `Permission`,
  `UserRole`, and `RolePermission`.
- **Account security:** `EmailVerificationToken`, `PasswordResetToken`, and
  `RefreshSession`.
- **Teaching and content:** `Course`, `CourseEnrollment`, `Question`,
  `QuestionOption`, `GenerationJob`, and `GenerationJobFile`.
- **Exams and grading:** `Exam`, `ExamQuestion`, `ExamAttempt`,
  `AttemptQuestion`, `AttemptQuestionOption`, `StudentAnswer`, and `ExamResult`.
- **Auditing:** `ActivityLog` and `ResultAdjustment`.

Alembic migrations in `backend/migrations/versions/` are the source of truth for
database schema changes. Create a migration after changing models with:

```powershell
uv run alembic revision --autogenerate -m "describe the schema change"
```

Review generated migrations before applying them. Then run
`uv run alembic upgrade head` to apply the updated schema.

## Development checks

Run the backend test suite:

```powershell
uv run pytest
```

Run Ruff lint checks:

```powershell
uv run ruff check backend
```

## Operational notes

- The API checks every 15 seconds for scheduled exam publication/closure,
  expired attempts, and results ready for release.
- With `APP_ENV=development`, email-verification and password-reset tokens are
  printed to the API console for local testing.
- Do not expose production credentials, database URLs, or JWT secrets in source
  control, logs, or issue reports.
