# Frontend (HTML5, CSS3, Vanilla JavaScript)

Responsive multi-portal user interface communicating strictly with backend REST APIs (`/api/*`). Never connects directly to the database or stores secrets.

## Structure
- `src/assets/images/` — Bespoke generated illustrations matching the PRD sage and forest-green palette (`#E4EEEA`, `#A9CDB8`, `#3E8E7E`, `#123B36`).
- `src/css/` — Design system (`style.css`) and mobile/tablet breakpoints (`responsive.css`).
- `src/js/` — API wrapper, auth guard, shared UI utilities, and role portal controllers.
- `src/pages/` — `landing.html`, `login.html`, `register.html`, `student.html`, `recruiter.html`, `mentor.html`, `admin.html`.
