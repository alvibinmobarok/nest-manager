export const WORK_CATEGORIES = [
  ["plumbing", "Plumbing"],
  ["electrical", "Electrical"],
  ["furniture", "Furniture"],
  ["appliance", "Appliance"],
  ["cleaning", "Cleaning"],
  ["internet", "Internet"],
  ["pest_control", "Pest control"],
  ["other", "Other"],
];
export const PRIORITIES = [
  ["low", "Low"],
  ["medium", "Medium"],
  ["high", "High"],
  ["urgent", "Urgent"],
];
export const SLA_HOURS = { urgent: 24, high: 72, medium: 120, low: 240 };

export const WORK_STATUS = {
  open: "Reported",
  assigned: "Assigned",
  in_progress: "Being fixed",
  resolved: "Fixed, check it",
  closed: "Closed",
  cancelled: "Cancelled",
};

export const COMPLAINT_CATEGORIES = [
  ["noise", "Noise"],
  ["cleanliness", "Cleanliness"],
  ["security", "Security"],
  ["facility", "Facilities"],
  ["staff", "Staff"],
  ["neighbour", "Neighbour"],
  ["food", "Food"],
  ["other", "Other"],
];

export const VISIT_STATUS = {
  pending: "Waiting for manager",
  approved: "Expected",
  rejected: "Not allowed",
  cancelled: "Cancelled",
  checked_in: "Inside",
  checked_out: "Left",
  expired: "Expired",
};

export const label = (pairs, key) => pairs.find(([k]) => k === key)?.[1] ?? key;
