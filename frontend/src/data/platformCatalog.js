export const PLATFORM_CATALOG = [
  {
    slug: 'naukri',
    name: 'Naukri',
    integration_type: 'Enterprise / ATS Partner API',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    notes:
      'No public self-serve job search API. Permitted integration requires an official Info Edge / Naukri enterprise or ATS partnership.',
  },
  {
    slug: 'linkedin',
    name: 'LinkedIn',
    integration_type: 'Talent Solutions OAuth API',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    official_docs_url: 'https://learn.microsoft.com/en-us/linkedin/talent/job-postings/overview',
    notes:
      'Public job search API deprecated. Official access requires LinkedIn Talent Solutions Partner approval.',
  },
  {
    slug: 'foundit',
    name: 'Foundit',
    integration_type: 'Enterprise / ATS Partner API',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    notes:
      'No public developer API. Integrations are restricted to commercial ATS/enterprise partnerships.',
  },
  {
    slug: 'indeed_india',
    name: 'Indeed India',
    integration_type: 'Partner GraphQL API (Job Sync)',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    official_docs_url: 'https://docs.indeed.com/job-sync-api/',
    notes:
      'Legacy Publisher API retired. Current Job Sync API requires approved onboarding via Indeed Partner Console.',
  },
  {
    slug: 'apna',
    name: 'Apna',
    integration_type: 'B2B Partner API',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    notes:
      'No self-serve developer API. Requires direct B2B partner authorization.',
  },
  {
    slug: 'wellfound',
    name: 'Wellfound',
    integration_type: 'ATS Partner Feed',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    notes:
      'No open public job search REST API. Limited to approved ATS partner feeds.',
  },
  {
    slug: 'jobright',
    name: 'Jobright',
    integration_type: 'Consumer Copilot (No Public API)',
    integration_status: 'partner_approval_required',
    is_enabled: false,
    notes:
      'No public developer API. Roles found on Jobright can be tracked manually in your JobTrack workspace.',
  },
];
