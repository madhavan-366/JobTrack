/**
 * Pure client-side compatibility scorer mirroring backend Phase 1 scoring rules.
 */
export function computeClientMatch(job, preferences, resumeDraft) {
  const userSkills = new Set(
    [...(preferences.skills || []), ...(resumeDraft?.extractedSkills || [])]
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean)
  );
  const jobSkills = (job.skills || []).map((s) => s.trim()).filter(Boolean);

  const matchedSkills = jobSkills.filter((s) => userSkills.has(s.toLowerCase()));
  const missingSkills = jobSkills.filter((s) => !userSkills.has(s.toLowerCase()));

  const skillScore =
    jobSkills.length > 0 ? Math.round((matchedSkills.length / jobSkills.length) * 100) : 0;

  const prefChecks = [];
  if (preferences.workModes?.length && job.workMode) {
    prefChecks.push(preferences.workModes.includes(job.workMode));
  }
  if (preferences.experienceLevels?.length && job.experienceLevel) {
    prefChecks.push(preferences.experienceLevels.includes(job.experienceLevel));
  }
  if (preferences.employmentTypes?.length && job.employmentType) {
    prefChecks.push(preferences.employmentTypes.includes(job.employmentType));
  }
  if (preferences.preferredLocations?.length && job.location) {
    const loc = job.location.toLowerCase();
    prefChecks.push(
      preferences.preferredLocations.some((pref) => loc.includes(pref.toLowerCase()))
    );
  }

  const prefScore =
    prefChecks.length > 0
      ? Math.round((prefChecks.filter(Boolean).length / prefChecks.length) * 100)
      : 0;

  const hasSkillInput = userSkills.size > 0 && jobSkills.length > 0;
  const overallScore = hasSkillInput
    ? Math.round(skillScore * 0.7 + prefScore * 0.3)
    : prefScore;

  const eligibility =
    overallScore >= 75 ? 'Strong Fit' : overallScore >= 45 ? 'Partial Fit' : 'Needs Review';

  return {
    overallScore,
    skillScore,
    prefScore,
    matchedSkills,
    missingSkills,
    eligibility,
  };
}
