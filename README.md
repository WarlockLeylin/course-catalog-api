# course-catalog-api

Backend of the course catalog: FastAPI, SQLAlchemy, PostgreSQL, Alembic migrations,
GraphQL on Strawberry, and JWT login with roles (Labs 4-9, "Advanced Web Technologies").

## How to run

You need Python 3.11 or newer and PostgreSQL 16 or newer.

Once, as the `postgres` superuser, create the role and the database:

```sql
CREATE ROLE catalog_app LOGIN PASSWORD 'change-me';
CREATE DATABASE course_catalog OWNER catalog_app;
```

Then, from the project folder:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env
# Generate a 256-bit secret key and paste it into .env as SECRET_KEY=...
python -c "import secrets; print(secrets.token_hex(32))"

alembic upgrade head
psql -h localhost -U catalog_app -d course_catalog -v ON_ERROR_STOP=1 -f seed.sql
python seed_users.py
fastapi dev main.py
```

REST docs: http://localhost:8000/docs. GraphiQL: http://localhost:8000/graphql.

Demo users (course passwords; a real project never publishes them):

| E-mail | Role | Password |
|--------|------|----------|
| admin@example.com | admin | admin-demo-password |
| aigerim@example.com | student (student 1) | aigerim-demo-pass |
| daniyar@example.com | student (student 2) | daniyar-demo-pass |
| asel@example.com | student (student 3) | asel-demo-password |

`seed.sql` also clears `users`: after it, always run `python seed_users.py`.

## Access matrix

The codes come from `python try_access.py` (14 of 14 as expected). The "-" cell: the
administrator has no student profile, so there is nobody to enroll "for yourself".

| Request | Anonymous | Student | Administrator |
|---------|-----------|---------|---------------|
| `GET /courses` | 200 | 200 | 200 |
| `GET /me` | 401 | 200 | 200 |
| `GET /enrollments` | 401 | 403 | 200 |
| `POST /enrollments`, for yourself | 401 | 201 | - |
| `POST /enrollments`, for another | 401 | 403 | 201 |

## Open spots

Found by `scan_routes.py` and `scan_graphql.py`; not closed in this lab.

| Route or field | Verdict | How to close it |
|----------------|---------|-----------------|
| `GET /` | by design: public health/status root endpoint | no need to close it |
| `GET /courses` | by design: the catalog is open to everyone | no need to close it |
| `GET /courses/{id}` | by design: course details are public | no need to close it |
| `POST /courses/{id}/like` | a hole: an anonymous caller can inflate likes indefinitely | require `CurrentUser` and track one like per user |
| `POST /students` | a hole: anyone can create arbitrary student records | restrict with `AdminUser` (or tie to self-registration) |
| `GET /students/{id}` | a hole: exposes any student's personal profile and e-mail | require `CurrentUser` and check `can_access_student(user, student_id)` |
| `GET /students/{id}/enrollments` | a hole: exposes any student's enrolled courses | require `CurrentUser` and check `can_access_student(user, student_id)` |
| `GET /stats/courses` | by design: aggregated enrollment counts without PII | no need to close it (or restrict to `AdminUser` if internal) |
| GraphQL `courses` | by design: public catalog list | no need to close it |
| GraphQL `course` | by design: public course lookup | no need to close it |
| GraphQL `student` | a hole: anonymous callers can read student names and IDs | add `permission_classes=[IsAuthenticated]` and check `can_access_student` |
| GraphQL `enrollments` | a hole: exposes all enrollment records across students | add `permission_classes=[IsAdmin]` (matching `GET /enrollments`) |
| GraphQL `Course.enrollments` | a hole: exposes all enrollments on a course to anyone | add `permission_classes=[IsAdmin]` on the field |
| GraphQL `Student.enrollments` | a hole: leaks any student's enrollments without login | add `permission_classes=[IsSelfOrAdmin]` on the field |
| GraphQL `enroll` | a hole: bypasses REST checks and enrolls any student without a token | require authentication and enforce `can_access_student` inside resolver/service |
| GraphQL `likeCourse` | a hole: anonymous callers can inflate course likes via GraphQL | add `permission_classes=[IsAuthenticated]` and enforce per-user like uniqueness |

## Threat table

| Where | What can break | How it is covered | How I checked |
|-------|----------------|-------------------|---------------|
| The login form | User enumeration via error messages or response timing; brute-force password guessing | Uniform 401 `"Incorrect email or password"` with `WWW-Authenticate: Bearer`; `DUMMY_HASH` verified when e-mail is unknown | `try_auth.py` (6/6) and Experiment 2 (`try_timing.py`: `67.6 ms` vs `68.2 ms` with protection vs `5.9 ms` vs `73.7 ms` without) |
| Passwords and the key | Plaintext password leak in DB dump; weak/missing JWT signing key; leaked `.env` | Argon2id (`PasswordHash.recommended()`, 64 MiB, 3 passes, 4 threads); `Field(min_length=32)` with no default in `config.py`; `.env` in `.gitignore` | `check_users.py` (4/4) and Experiment 1 (`ValidationError` on missing/short key; salted ~70-95 ms hashes) |
| Token and role | Forged tokens (`alg: none`, wrong key, edited payload, expired, missing `exp`, wrong `iss`); stale admin privileges | Strict `jwt.decode` (`algorithms=["HS256"]`, `issuer="course-catalog-api"`, `require=["exp", "sub", "iss"]`); role fetched from PostgreSQL on every request | Experiment 3 (`try_tokens.py`: 9/9 vs 3/9 without signature check) and Experiment 4 (live DB role update immediately flips `200`/`403`) |
| Permissions on objects | BOLA (`studentId` spoofing); forgotten endpoints; GraphQL queries exposing closed fields via alternate paths | `require_admin` & `can_access_student` in REST; `IsAuthenticated`, `IsAdmin`, and field-level nullable `IsSelfOrAdmin` on `Student.email` in GraphQL; route scanners | `try_access.py` (14/14), Experiment 5, `try_graphql_access.py` (9/9), Experiment 6, `scan_routes.py`, `scan_graphql.py` |
| Cookie and Next.js | XSS token theft; CSRF; relying only on optimistic proxy checks without server verification | `httpOnly`, `secure`, `sameSite="lax"`, `path="/"`, `maxAge=900` cookie; `proxy.ts` cookie check + `verifySession()` calling `GET /me` in `lib/dal.ts` | Browser DevTools check (`document.cookie === ""`) and Experiment 7 (forged cookie blocked by `verifySession()` with 307 -> `/login`) |
| Logout and lifetime | Stolen JWT remains valid after client deletes its cookie until `exp` expires | 15-minute `exp` limit on access tokens; server-side cookie deletion on logout | Experiment 8 (copied token still returns `200` on `GET /me` for up to 15 minutes after logout) |

Deliberately not closed:

- **Limiting login attempts:** In a multi-process deployment, in-memory counters do not share state across workers, so rate-limiting counters belong in a shared fast store such as Redis (with TTL keys) or a database table. Locking solely by target e-mail allows an attacker to trigger denial-of-service lockouts against legitimate users' accounts, so limits should combine per-IP / subnet throttling with progressive backoff rather than pure e-mail lockouts.
- **The token after "Log out":** Because stateless JWTs contain no server-side session record, deleting the browser cookie stops that browser from sending the token but cannot invalidate an already-copied string until `exp`. For this project, a `token_version` column on `users` (incremented on logout-all and checked against a `ver` claim) is the cleanest choice because `get_optional_user` already queries `User` by primary key on every authenticated request, adding zero extra database round-trips.

## Experiment log

| No. | Experiment | What I saw | Cause | How I fixed it |
|-----|------------|------------|-------|----------------|
| 1 | no key, a short key; two hashes of one password | `ValidationError` (`Field required` and `String should have at least 32 characters`); two hashes of the same password differed (`h1 == h2` is `False`) | Pydantic enforces `min_length=32` with no fallback default; Argon2id generates a fresh random salt per hash and uses memory-hard parameters (`m=65536,t=3,p=4`) | Restored the 64-hex-char `SECRET_KEY` in `.env` |
| 2 | login time with and without `DUMMY_HASH` | With protection: `67.6 ms` (unknown) vs `68.2 ms` (known); without protection: `5.9 ms` (unknown) vs `73.7 ms` (known) - ~12.5x faster | Skipping Argon2id verification on missing users leaks account existence via response latency | Restored `auth.py` (`git restore auth.py`) so `DUMMY_HASH` is always verified |
| 3 | nine forged tokens; signature check turned off | `9 of 9` normally; with `verify_signature: False`, `3 of 9` passed and forged tokens logged in as `admin@example.com` | Disabling signature verification skips HMAC validation as well as `exp`, `iss`, and `require` checks | Restored `security.py` (`git restore security.py`) |
| 4 | the role changes in the database, the token is the same | Demoting `admin@example.com` to `student` immediately turned `GET /enrollments` from `200` to `403` on the same token; promoting Aigerim flipped `403` to `200` | `get_optional_user` loads `User` from PostgreSQL on every request instead of trusting a static role claim in the JWT | Restored original roles (`admin` and `student`) in PostgreSQL |
| 5 | the owner check in `POST /enrollments` removed | `try_access.py` dropped to `13 of 14` (`POST /enrollments, for another` returned `201` instead of `403`), letting Aigerim enroll Daniyar | Without `can_access_student`, the endpoint trusted `studentId` from the JSON payload (BOLA) | Deleted the test enrollment and restored `main.py` (`git restore main.py`) |
| 6 | the path closed, not the field; the closed field not nullable | (a) Removing `IsSelfOrAdmin` on `Student.email` leaked emails via `student(id)` and `enrollments` (`7 of 9`); (b) removing `| None` nulled the entire `student` / `data` object on denial | GraphQL exposes types through multiple root paths, and non-nullable field errors bubble up to the nearest nullable parent | Restored `graphql_api.py` (`git restore graphql_api.py`) |
| 7 | a forged cookie; protection only in `proxy.ts` | With `verifySession()`, forged cookie redirected (`307` -> `/login`) after API returned `401`; without `verifySession()`, `/account` returned `200` ("Secret account data") | `proxy.ts` only checks cookie existence (`cookies.has("session")`) without validating the JWT signature | Restored `app/account/page.tsx` (`git restore app/account/page.tsx`) |
| 8 | the token after "Log out" | After clicking "Log out" and clearing the browser cookie, sending the previously copied JWT to `GET /me` still returned `200` with Aigerim's profile | JWT verification is stateless until `exp` (15 minutes); clearing the cookie only removes it from the browser | Relied on 15-minute `exp` (and implemented `token_version` revocation in Bonus Task 3) |

## Decisions

- **Role read from the database on every request:** The protection sits on the live database lookup rather than a static claim in the JWT. We pay one primary-key `SELECT` on `users` per authenticated request, and in return we get instant privilege revocation when an administrator is demoted or an account is deactivated.
- **Nullable closed GraphQL field on the type rather than the root query:** The protection sits on the field (`StudentType.email`), not on the root query (`Query.students`), so every path (`students`, `student(id)`, and `enrollments -> student`) enforces `IsSelfOrAdmin`. Making the field `str | None` ensures that denying access returns `null` for `email` with an entry in `errors`, instead of nulling out the entire `Student` or `enrollments` list.
- **Why `proxy.ts` alone is not enough:** `proxy.ts` only checks whether a cookie named `session` exists (`request.cookies.has("session")`) without validating its signature, so a fabricated cookie passes it. Placing `verifySession()` in the Data Access Layer (`lib/dal.ts`) right next to data access guarantees that every protected render verifies the token against `GET /me`.

## Bonus

- **Task 1 (Closed-by-default router):** Wrapping routes in `APIRouter(dependencies=[Depends(get_current_user)])` enforces authentication automatically on every attached route without per-endpoint boilerplate. Protected routes (`POST /courses/{id}/like`, `POST /students`, `GET /students/{id}`, `GET /students/{id}/enrollments`, `GET /me`, `GET /enrollments`, `POST /enrollments`) belong inside this router, while public catalog routes (`GET /`, `GET /courses`, `GET /courses/{id}`, `GET /stats/courses`) stay on the public app/router[cite: 1].
- **Task 2 (Transparent hash upgrade):** `password_hash.verify_and_update()` upgraded Daniyar's legacy hash from `m=1024,t=1,p=1` to the recommended `m=65536,t=3,p=4` parameters upon successful login[cite: 1]. This upgrade must happen at login because it is the only moment the server receives the plaintext password; accounts that never log in retain their old hash until their next sign-in or a password reset[cite: 1].
- **Task 3 (Log out on all devices via `token_version`):** Incrementing `users.token_version` in `POST /auth/logout-all` immediately invalidates every active JWT issued with an older `ver` claim across all browsers and devices, though it cannot revoke a single device's token independently without per-token `jti` tracking[cite: 1]. In the Next.js frontend, the logout Server Action should call `POST /auth/logout-all` with the bearer token before calling `deleteSession()`[cite: 1].
