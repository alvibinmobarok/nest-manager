export const CONDITIONS = [
  ["good", "Good"],
  ["fair", "Fair"],
  ["damaged", "Damaged"],
  ["missing", "Missing"],
];

export const DOCUMENT_TYPES = [
  ["nid", "National ID card"],
  ["student_id", "Student ID"],
  ["passport", "Passport"],
  ["birth_certificate", "Birth certificate"],
  ["photo", "Photo"],
  ["income_proof", "Proof of income"],
  ["other", "Other"],
];
export const documentType = (key) => DOCUMENT_TYPES.find(([k]) => k === key)?.[1] ?? key;

export const ASSET_CATEGORIES = [
  ["furniture", "Furniture"],
  ["appliance", "Appliance"],
  ["electronics", "Electronics"],
  ["fixture", "Fixture"],
  ["other", "Other"],
];

export const DEPOSIT_METHODS = [
  ["cash", "Cash"],
  ["bkash", "bKash"],
  ["nagad", "Nagad"],
  ["bank", "Bank transfer"],
  ["card", "Card"],
];

export const DEDUCTION_CATEGORIES = [
  ["damage", "Damage"],
  ["cleaning", "Cleaning"],
  ["key_loss", "Lost key"],
  ["other", "Other"],
];

export const CONTRACT_STATUS_TEXT = {
  pending_acceptance: "Waiting for the tenant to sign",
  active: "Active",
  expiring: "Ending soon",
  expired: "Ended",
  terminated: "Ended early",
  cancelled: "Declined",
};
