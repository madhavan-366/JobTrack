# JobTrack Platform Integration Research & Strategy

## Policy Commitments

JobTrack strictly adheres to legal, compliant data access:
- **No unauthorized web scraping** of protected or Terms-of-Service-restricted job boards.
- **No CAPTCHA solving or login restriction bypasses**.
- **No fabricated or mock job listings** presented as real search results.
- **Independent adapters** (`backend/app/adapters/`) so each source can be enabled only when official credentials, partner approvals, or permitted feeds are configured.

## Assessment of the Seven Target Platforms

| Platform | Public Search API? | Official / Permitted Integration Pathway | Phase 1 Adapter Status |
| --- | --- | --- | --- |
| **Naukri** | No | Commercial / Enterprise ATS partner agreements via Info Edge (no self-serve developer portal). | `partner_approval_required` (`is_enabled=false`) |
| **LinkedIn** | No (legacy v1 deprecated) | LinkedIn Talent Solutions Partner Program & OAuth 2.0 ([Job Posting API docs](https://learn.microsoft.com/en-us/linkedin/talent/job-postings/overview)). Restricted to vetted recruitment/ATS partners. | `partner_approval_required` (`is_enabled=false`) |
| **Foundit** | No | Enterprise B2B / ATS partner provisioning only (formerly Monster India). | `partner_approval_required` (`is_enabled=false`) |
| **Indeed India** | No (Publisher API retired) | Official [Indeed Job Sync API](https://docs.indeed.com/job-sync-api/) (GraphQL, OAuth 2.0 via Indeed Partner Console) for approved partners. Legacy XML/JSON Publisher job search API is retired. | `partner_approval_required` (`is_enabled=false`) |
| **Apna** | No | Direct B2B / commercial partnership required; no public self-serve API. | `partner_approval_required` (`is_enabled=false`) |
| **Wellfound** | No | Approved ATS partner integrations (e.g., Greenhouse, Lever, Workable); no open public search REST API. | `partner_approval_required` (`is_enabled=false`) |
| **Jobright** | No | Consumer AI job search assistant without a public developer API. | `partner_approval_required` (`is_enabled=false`) |

## Permitted Expansion Pathways for Phase 2+

Because all seven target platforms restrict open programmatic job search:
1. **Partner Onboarding**: Apply for official partner API access (e.g., LinkedIn Talent Solutions, Indeed Partner Console) and drop OAuth credentials into the corresponding adapter without altering core services or database schemas.
2. **Permitted ATS & Aggregator Feeds**: Add compliant adapters for public company ATS board APIs (such as Greenhouse Job Board API or Lever Postings API) or licensed job-aggregator APIs in Phase 2.
3. **User-Initiated Job Import**: Allow authenticated users to manually paste a job description or URL they discovered on any of the seven platforms so Gemini can analyze fit and add it to their personal Application Tracker.
