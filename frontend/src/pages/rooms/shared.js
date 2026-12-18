export const ROOM_TYPES = [
  ["single", "Single"],
  ["double", "Double"],
  ["triple", "Triple"],
  ["dormitory", "Dormitory"],
  ["studio", "Studio flat"],
  ["apartment", "Apartment"],
];

export const AMENITY_LABELS = {
  wifi: "Wi-Fi",
  ac: "AC",
  attached_bath: "Attached bath",
  balcony: "Balcony",
  hot_water: "Hot water",
  study_table: "Study table",
  wardrobe: "Wardrobe",
  laundry: "Laundry",
  kitchen: "Kitchen",
  generator: "Generator backup",
  lift: "Lift",
  cctv: "CCTV",
  parking: "Parking",
  meals: "Meals",
};

export const amenity = (key) => AMENITY_LABELS[key] ?? key.replace(/_/g, " ");
export const roomType = (key) => ROOM_TYPES.find(([k]) => k === key)?.[1] ?? key;

export const MIN_STAY_DAYS = 30;
