# Official Job Sources

1. **Greenhouse Job Board API**
   - Endpoint: `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`
   - Auth: None (public job board endpoint per company board token).
   - Notes: Returns JSON `jobs` list; filter by keyword/location locally.

2. **Lever Postings API**
   - Endpoint: `https://api.lever.co/v0/postings/{company_slug}?mode=json`
   - Auth: None (public postings endpoint per company slug).
   - Notes: Returns JSON array of postings; filter by keyword/location locally.

3. **Adzuna API**
   - Endpoint: `https://api.adzuna.com/v1/api/jobs/in/search/1`
   - Auth: `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` (optional; stored in `.env`).
   - Attribution: Display "Jobs by Adzuna" when showing Adzuna results.

4. **Remotive API**
   - Endpoint: `https://remotive.com/api/remote-jobs?search={query}`
   - Auth: None (public remote jobs API).
   - Attribution & Limits: Display "Jobs by Remotive" with link to `https://remotive.com`; cache responses in SQLite to respect rate limits.
