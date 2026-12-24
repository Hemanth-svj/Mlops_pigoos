export const HEALTH_STATUS_OPTIONS = [
  { value: "healthy", label: "Healthy" },
  { value: "under_observation", label: "Under Observation" },
  { value: "under_treatment", label: "Under Treatment" },
  { value: "sick", label: "Sick" },
  { value: "quarantined", label: "Quarantined" },
  { value: "deceased", label: "Deceased" },
  { value: "sold", label: "Sold" },
];

export const PIG_CATEGORY_OPTIONS = [
  { value: "sow", label: "Sow" },
  { value: "gilt", label: "Gilt" },
  { value: "boar", label: "Boar" },
  { value: "piglet", label: "Piglet" },
  { value: "grower", label: "Grower" },
  { value: "finisher", label: "Finisher" },
];

export const REPRODUCTIVE_STATUS_OPTIONS = [
  { value: "open", label: "Open" },
  { value: "in_heat", label: "In Heat" },
  { value: "mated", label: "Mated" },
  { value: "pregnant", label: "Pregnant" },
  { value: "lactating", label: "Lactating" },
  { value: "weaned", label: "Weaned" },
  { value: "retired", label: "Retired" },
];

export const ACQUISITION_SOURCE_OPTIONS = [
  { value: "born_on_farm", label: "Born on Farm" },
  { value: "purchased", label: "Purchased" },
];

export function calculateAgeLabel(dateOfBirth) {
  if (!dateOfBirth) return "Unknown";
  const dob = new Date(dateOfBirth);
  if (Number.isNaN(dob.getTime())) return "Unknown";
  const now = new Date();
  const diffDays = Math.floor((now - dob) / (1000 * 60 * 60 * 24));
  if (diffDays < 0) return "Invalid";
  if (diffDays < 30) return `${diffDays}d`;
  const months = Math.floor(diffDays / 30.4375);
  if (months < 12) return `${months}m`;
  const years = Math.floor(months / 12);
  const remMonths = months % 12;
  return remMonths > 0 ? `${years}y ${remMonths}m` : `${years}y`;
}

export function formatDate(value) {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleDateString();
}

export const BREEDING_STAGE_LABELS = {
  heat: "Heat Detected",
  mating: "Mated",
  pregnancy: "Pregnant",
  farrowing: "Farrowed",
  weaning: "Weaning",
  next_breeding: "Ready for Next Breeding",
  closed: "Not Pregnant / Closed",
};

export const BREEDING_STAGE_OPTIONS = [
  { value: "heat", label: "Heat Detected" },
  { value: "mating", label: "Mated" },
  { value: "pregnancy", label: "Pregnant" },
  { value: "farrowing", label: "Farrowed" },
  { value: "weaning", label: "Weaning" },
  { value: "next_breeding", label: "Ready for Next Breeding" },
  { value: "closed", label: "Not Pregnant / Closed" },
];

export function estimateFarrowingDate(matingDateStr, gestationDays = 114) {
  if (!matingDateStr) return "";
  const parts = String(matingDateStr).split("-").map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return "";
  const [year, month, day] = parts;
  const dt = new Date(Date.UTC(year, month - 1, day));
  dt.setUTCDate(dt.getUTCDate() + Number(gestationDays || 114));
  return dt.toISOString().split("T")[0];
}

export const VACCINE_STATUS_OPTIONS = [
  { value: "scheduled", label: "Scheduled" },
  { value: "completed", label: "Completed" },
  { value: "overdue", label: "Overdue" },
  { value: "skipped", label: "Skipped" },
];

export const VACCINE_REMINDER_FILTERS = [
  { value: "completed", label: "Completed" },
  { value: "due_today", label: "Due Today" },
  { value: "upcoming", label: "Upcoming" },
  { value: "overdue", label: "Overdue" },
  { value: "skipped", label: "Skipped" },
];

export const ADMINISTRATION_METHOD_OPTIONS = [
  "Intramuscular (IM)",
  "Subcutaneous (SC)",
  "Intranasal",
  "Oral",
];

export const HEALTH_EVENT_TYPE_OPTIONS = [
  { value: "clinical_observation", label: "Clinical Observation" },
  { value: "treatment", label: "Treatment" },
  { value: "quarantine", label: "Quarantine" },
  { value: "weight_check", label: "Weight Check" },
  { value: "mortality", label: "Mortality" },
];

export const HEALTH_OUTCOME_OPTIONS = [
  { value: "ongoing", label: "Ongoing" },
  { value: "recovered", label: "Recovered" },
  { value: "isolated", label: "Isolated / Quarantined" },
  { value: "chronic", label: "Chronic" },
  { value: "deceased", label: "Deceased" },
];

export const SEVERITY_OPTIONS = [
  { value: "mild", label: "Mild" },
  { value: "moderate", label: "Moderate" },
  { value: "severe", label: "Severe" },
  { value: "critical", label: "Critical" },
];

export const SUPPLIER_TYPE_OPTIONS = [
  { value: "livestock", label: "Livestock Breeder / Trader" },
  { value: "feed", label: "Animal Feed Supplier" },
  { value: "veterinary", label: "Veterinary Pharmacy" },
  { value: "vaccine", label: "Vaccine Distributor" },
  { value: "equipment", label: "Farm Equipment" },
  { value: "biosecurity", label: "Biosecurity & Sanitation" },
  { value: "general", label: "General Vendor" },
];

export const PAYMENT_STATUS_OPTIONS = [
  { value: "pending", label: "Pending" },
  { value: "partially_paid", label: "Partially Paid" },
  { value: "paid", label: "Paid" },
  { value: "overdue", label: "Overdue" },
];

export const PAYMENT_METHOD_OPTIONS = [
  { value: "bank_transfer", label: "Bank Transfer" },
  { value: "upi", label: "UPI" },
  { value: "cash", label: "Cash" },
  { value: "cheque", label: "Cheque" },
  { value: "card", label: "Card" },
  { value: "credit", label: "Supplier Credit" },
  { value: "other", label: "Other" },
];

export const RECEIPT_STATUS_OPTIONS = [
  { value: "pending", label: "Pending Receipt" },
  { value: "partial", label: "Partially Received" },
  { value: "received", label: "Received" },
];

export const PURCHASE_UNIT_OPTIONS = [
  "kg",
  "bags",
  "liters",
  "mL",
  "doses",
  "vials",
  "units",
  "head",
  "boxes",
];

export function formatCurrency(amount) {
  const num = Number(amount || 0);
  return `₹${num.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export const LOCATION_ZONE_OPTIONS = [
  { value: "pig_housing", label: "Pig Housing" },
  { value: "breeding_area", label: "Breeding Area" },
  { value: "farrowing", label: "Farrowing Area" },
  { value: "gestation", label: "Gestation Area" },
  { value: "nursery", label: "Nursery Area" },
  { value: "grower", label: "Grower Pen" },
  { value: "boar_pen", label: "Boar Pen" },
  { value: "quarantine", label: "Isolation / Quarantine Area" },
  { value: "feed_store", label: "Feed Storage" },
  { value: "veterinary_area", label: "Veterinary / Treatment Area" },
  { value: "cleaning_area", label: "Cleaning & Disinfection Area" },
  { value: "entry_gate", label: "Entry Gate" },
];

export const LOCATION_STATUS_OPTIONS = [
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
  { value: "sanitizing", label: "Sanitizing" },
  { value: "locked", label: "Locked" },
];

export const BIOSECURITY_LEVEL_OPTIONS = [
  { value: "controlled", label: "Controlled" },
  { value: "high_restriction", label: "High Restriction" },
  { value: "quarantine", label: "Quarantine Isolation" },
];

export const BIOSECURITY_CATEGORY_OPTIONS = [
  { value: "disease_exposure", label: "Disease Exposure Concern" },
  { value: "unauthorized_entry", label: "Unauthorized Entry" },
  { value: "hygiene_violation", label: "Hygiene Violation" },
  { value: "cleaning_issue", label: "Cleaning / Disinfection Issue" },
  { value: "animal_movement", label: "Animal Movement Concern" },
  { value: "quarantine_action", label: "Quarantine Event" },
  { value: "sanitation", label: "Sanitation" },
  { value: "disinfection", label: "Disinfection" },
  { value: "visitor_entry", label: "Visitor Entry" },
  { value: "vehicle_entry", label: "Vehicle Entry" },
  { value: "breach_incident", label: "Breach Incident" },
  { value: "checklist", label: "Compliance Checklist" },
  { value: "other", label: "Other Biosecurity Event" },
];

export const BIOSECURITY_SEVERITY_OPTIONS = [
  { value: "info", label: "Info" },
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export const RESOLUTION_STATUS_OPTIONS = [
  { value: "open", label: "Open" },
  { value: "in_progress", label: "In Progress" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];

export const CLEANING_STATUS_OPTIONS = [
  { value: "pending", label: "Pending" },
  { value: "in_progress", label: "In Progress" },
  { value: "completed", label: "Completed" },
  { value: "overdue", label: "Overdue" },
];
