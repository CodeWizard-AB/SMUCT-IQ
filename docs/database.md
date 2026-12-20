# Database Overview

SMUCT IQ uses PostgreSQL through SQLModel and Alembic. UUIDs are used as primary
keys, timestamps are stored in UTC, and token values are stored only as hashes.

## Existing Models

### Identity and authentication

| Table | Purpose | Important fields |
| --- | --- | --- |
| `users` | Application user accounts | `email`, `password_hash`, `full_name`, `is_active`, `is_verified` |
| `email_verification_tokens` | Email verification requests | `user_id`, `token_hash`, `expires_at`, `used_at` |
| `password_reset_tokens` | Password reset requests | `user_id`, `token_hash`, `expires_at`, `used_at` |
| `refresh_sessions` | Refresh-token sessions and device tracking | `user_id`, `token_hash`, `expires_at`, `revoked_at`, `replaced_by_session_id` |

The authentication models use `created_at` and `updated_at` from
`TimestampMixin`. Token records store SHA-256-style hashes rather than the
original token values.

### Authorization

| Table | Purpose |
| --- | --- |
| `roles` | Named roles such as administrator, teacher, or student |
| `permissions` | Reusable permission codes |
| `user_roles` | Associates users with roles |
| `role_permissions` | Associates roles with permissions |

Both association tables use composite primary keys consisting of their two
foreign keys.

### Question bank

| Table | Purpose | Important fields |
| --- | --- | --- |
| `questions` | Teacher-created questions | `created_by`, `generation_job_id`, `question_text`, `question_type`, `difficulty`, `explanation`, `status`, `source_type`, `topic`, `marks`, `educational_level`, `language`, `correct_answer` |
| `question_options` | Multiple-choice answers | `question_id`, `option_text`, `position`, `is_correct` |

`questions.created_by` references `users.id`. Each question option references
its question through `question_options.question_id`, and deleting a question
cascades to its options. Option positions are unique within a question and are
restricted to the range 1–4. The initial model supports draft, manual
multiple-choice questions; only one option should be marked correct in normal
service usage.

## Current Relationships

```text
users
  |-- email_verification_tokens
  |-- password_reset_tokens
  |-- refresh_sessions
  |-- refresh_sessions.replaced_by_session_id -> refresh_sessions.id
  |-- user_roles --> roles
  |-- questions.created_by

roles
  |-- user_roles
  `-- role_permissions --> permissions

questions
  `-- question_options
```

## Migration State

The initial Alembic revision creates the authentication, authorization, and
refresh-session tables. Question and question-option models are also present in
the application, but a question-bank migration must be added and applied before
they can be used in an existing PostgreSQL database.

## Upcoming Models

The examination workflow will add the following models and tables:

| Planned table | Purpose |
| --- | --- |
| `generation_jobs` | Tracks AI question-generation requests, progress, and outcomes |
| `exams` | Stores exam details and publication state |
| `exam_questions` | Assigns question-bank entries to exams with marks and ordering |
| `exam_attempts` | Represents one student's attempt at an exam |
| `attempt_questions` | Stores immutable question snapshots for an attempt |
| `attempt_question_options` | Stores immutable answer-option snapshots |
| `student_answers` | Records a student's selected answer for a snapshot question |
| `exam_results` | Stores the final score and grading result |

These are planned entities, not existing database tables. They should use
foreign keys for source records where appropriate, but snapshot and answer
tables must preserve the submitted attempt even if the question bank is later
edited or deleted.
