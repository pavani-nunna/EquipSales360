"""Shared vocabularies. Kept in one place so pages, services and tests agree."""

PROBLEM_NATURES = [
    "Prediction / pattern recognition from data",
    "Document, text or image understanding",
    "Content generation or conversational assistance",
    "Rule-based / deterministic process",
    "Information access or reporting",
    "Process inefficiency or ownership problem",
    "Other / not yet clear",
]
AI_SUITED_NATURES = PROBLEM_NATURES[:3]

# (key, label, help text) - each scored 1-5, or 0 = "Unknown".
CRITERIA = [
    ("repetition", "Task repetition / volume", "How often does this task or decision recur? 1 = rarely, 5 = constantly at high volume."),
    ("data_availability", "Data availability", "Is relevant historical data available? 1 = none, 5 = plentiful and accessible."),
    ("data_quality", "Data quality", "Is the data accurate, consistent and labelled where needed? 1 = poor, 5 = excellent."),
    ("pattern_complexity", "Pattern complexity", "Are the patterns too complex for fixed rules? 1 = simple rules suffice, 5 = complex, hard to write as rules."),
    ("business_impact", "Business impact", "Value of solving this. 1 = minor, 5 = major cost, safety or revenue effect."),
    ("feasibility", "Technical feasibility", "Can this realistically be built or bought with current technology and integration? 1 = very hard, 5 = straightforward."),
    ("risk_manageability", "Risk manageability", "Can the risks of errors be managed? 1 = errors would be severe and uncontrollable, 5 = errors are low-impact and recoverable."),
    ("human_oversight", "Human oversight feasibility", "Can people review and override outputs? 1 = not possible, 5 = easy and built into the process."),
    ("roi_potential", "ROI potential", "Expected return relative to likely cost. 1 = poor, 5 = very strong."),
    ("org_readiness", "Organisational readiness", "Are people, skills, sponsorship and process ready? 1 = not at all, 5 = fully ready."),
]
CRITERIA_KEYS = [c[0] for c in CRITERIA]

CLASSES = [
    "Strong AI Candidate",
    "Possible AI Candidate",
    "Traditional Automation Candidate",
    "Process Improvement Candidate",
    "Not Currently Suitable for AI",
]
CLASS_TONE = {
    "Strong AI Candidate": "success",
    "Possible AI Candidate": "info",
    "Traditional Automation Candidate": "navy",
    "Process Improvement Candidate": "warning",
    "Not Currently Suitable for AI": "danger",
}

READINESS_CATEGORIES = [
    "Leadership support and sponsorship",
    "Strategy and business alignment",
    "Data availability",
    "Data quality and governance",
    "Data infrastructure and integration",
    "Technical skills and AI literacy",
    "IT infrastructure and security",
    "Process maturity and documentation",
    "Change management capability",
    "Employee openness and trust",
    "Budget and funding",
    "Risk, ethics and governance",
]
CRITICAL_READINESS = [
    "Leadership support and sponsorship",
    "Data availability",
    "Data quality and governance",
    "Risk, ethics and governance",
]

VERIFICATION_STATUSES = ["Verified", "Based on supplied source", "Sample information", "Estimated", "Unverified"]
SCENARIOS = ["Conservative", "Expected", "Optimistic"]
DATA_LABELS = ["Actual", "Estimated", "Demonstration (simulated)"]

PROJECT_STAGES = [
    "Problem identified",
    "Discovery completed",
    "AI assessment completed",
    "Solution evaluated",
    "Business case prepared",
    "Approval pending",
    "Approved",
    "Implementation in progress",
    "Testing",
    "Employee adoption",
    "Completed",
    "Monitoring",
]

DECISION_TYPES = {
    "solution_selection": "Solution selection",
    "business_case": "Business case / investment",
    "implementation_plan": "Implementation plan",
    "risk_acceptance": "Risk acceptance",
    "project_closure": "Project closure",
    "other": "Other",
}
INDUSTRIES = ["Manufacturing", "Mining & construction", "Energy & utilities", "Logistics & transport",
              "Retail & consumer", "Financial services", "Healthcare", "Public sector", "Agriculture", "Other"]
