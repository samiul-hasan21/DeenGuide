// Presets use Bangladesh local time even when the phone is abroad.
const cities = {
  Barguna: [22.128, 90.11, 'বরগুনা'],
  Barishal: [22.819, 90.369, 'বরিশাল'],
  Bhola: [22.31, 90.764, 'ভোলা'],
  Jhalokati: [22.572, 90.182, 'ঝালকাঠি'],
  Patuakhali: [22.165, 90.407, 'পটুয়াখালী'],
  Pirojpur: [22.532, 89.992, 'পিরোজপুর'],
  Bandarban: [21.805, 92.365, 'বান্দরবান'],
  Brahmanbaria: [23.953, 91.083, 'ব্রাহ্মণবাড়ীয়া'],
  Chandpur: [23.261, 90.749, 'চাঁদপুর'],
  Chattogram: [22.447, 91.819, 'চট্টগ্রাম'],
  Cumilla: [23.437, 91.033, 'কুমিল্লা'],
  "Cox's Bazar": [21.476, 92.063, 'কক্সবাজার'],
  Feni: [22.995, 91.412, 'ফেনী'],
  Khagrachhari: [23.172, 91.956, 'খাগড়াছড়ি'],
  Lakshmipur: [22.851, 90.854, 'লক্ষ্মীপুর'],
  Noakhali: [22.658, 91.129, 'নোয়াখালী'],
  Rangamati: [22.825, 92.281, 'রাঙ্গামাটি'],
  Dhaka: [23.788, 90.251, 'ঢাকা'],
  Faridpur: [23.478, 89.836, 'ফরিদপুর'],
  Gazipur: [24.099, 90.446, 'গাজীপুর'],
  Gopalganj: [23.105, 89.899, 'গোপালগঞ্জ'],
  Kishoreganj: [24.378, 90.943, 'কিশোরগঞ্জ'],
  Madaripur: [23.222, 90.166, 'মাদারীপুর'],
  Manikganj: [23.841, 89.951, 'মানিকগঞ্জ'],
  Munshiganj: [23.526, 90.416, 'মুন্সিগঞ্জ'],
  Narayanganj: [23.724, 90.578, 'নারায়ণগঞ্জ'],
  Narsingdi: [24.003, 90.774, 'নরসিংদী'],
  Rajbari: [23.729, 89.561, 'রাজবাড়ী'],
  Shariatpur: [23.245, 90.415, 'শরিয়তপুর'],
  Tangail: [24.358, 90.0, 'টাঙ্গাইল'],
  Bagerhat: [22.329, 89.744, 'বাগেরহাট'],
  Chuadanga: [23.609, 88.849, 'চুয়াডাঙ্গা'],
  Jashore: [23.089, 89.175, 'যশোর'],
  Jhenaidah: [23.488, 89.087, 'ঝিনাইদহ'],
  Khulna: [22.366, 89.453, 'খুলনা'],
  Kushtia: [23.926, 89.018, 'কুষ্টিয়া'],
  Magura: [23.444, 89.433, 'মাগুরা'],
  Meherpur: [23.794, 88.707, 'মেহেরপুর'],
  Narail: [23.131, 89.578, 'নড়াইল'],
  Satkhira: [22.308, 89.143, 'সাতক্ষীরা'],
  Jamalpur: [24.977, 89.847, 'জামালপুর'],
  Mymensingh: [24.699, 90.43, 'ময়মনসিংহ'],
  Netrakona: [24.871, 90.845, 'নেত্রকোনা'],
  Sherpur: [25.083, 90.075, 'শেরপুর'],
  Bogura: [24.824, 89.38, 'বগুড়া'],
  Joypurhat: [25.093, 89.084, 'জয়পুরহাট'],
  Naogaon: [24.9, 88.752, 'নওগাঁ'],
  Natore: [24.381, 89.087, 'নাটোর'],
  Chapainababganj: [24.716, 88.264, 'চাঁপাইনবাবগঞ্জ'],
  Pabna: [24.053, 89.386, 'পাবনা'],
  Rajshahi: [24.468, 88.651, 'রাজশাহী'],
  Sirajganj: [24.392, 89.601, 'সিরাজগঞ্জ'],
  Dinajpur: [25.63, 88.786, 'দিনাজপুর'],
  Gaibandha: [25.298, 89.505, 'গাইবান্ধা'],
  Kurigram: [25.79, 89.695, 'কুড়িগ্রাম'],
  Lalmonirhat: [26.063, 89.237, 'লালমনিরহাট'],
  Nilphamari: [26.026, 88.93, 'নীলফামারী'],
  Panchagarh: [26.285, 88.579, 'পঞ্চগড়'],
  Rangpur: [25.651, 89.237, 'রংপুর'],
  Thakurgaon: [25.99, 88.345, 'ঠাকুরগাঁও'],
  Habiganj: [24.369, 91.432, 'হবিগঞ্জ'],
  Moulvibazar: [24.481, 91.916, 'মৌলভীবাজার'],
  Sunamganj: [24.94, 91.346, 'সুনামগঞ্জ'],
  Sylhet: [24.92, 91.988, 'সিলেট'],
};
const prayerNames = ['Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha'];
const nativePrayer = !!(APP && typeof APP.setPrayerSchedule === 'function');
let locationPref = ls.get('dg_prayer_place', null);
const alerts = new Set(ls.get('dg_prayer_alerts', []));
function prayerDay(offset = 0, base = new Date()) {
  const date =
    locationPref.city === 'custom' || locationPref.city === 'Current location'
      ? new Date(base)
      : new Date(+base + 21600000);
  if (!['custom', 'Current location'].includes(locationPref.city))
    return new Date(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + offset, 12);
  date.setDate(date.getDate() + offset);
  date.setHours(12, 0, 0, 0);
  return date;
}
function timetable(date) {
  const { lat, lon, method, asr } = locationPref;
  const params = adhan.CalculationMethod[method]();
  params.madhab = adhan.Madhab[asr];
  const times = new adhan.PrayerTimes(new adhan.Coordinates(lat, lon), date, params);
  return prayerNames.map((name) => times[name.toLowerCase()].getTime());
}
function syncPrayers() {
  if (!nativePrayer || !locationPref) return;
  const now = new Date(),
    rows = [];
  if (alerts.size) {
    for (let i = 0; i < 370; i++) rows.push(timetable(prayerDay(i, now)));
  }
  prayerNames.forEach((name, i) => {
    const dates = alerts.has(name)
      ? rows.map((row) => row[i]).filter((t) => Number.isFinite(t) && t > +now)
      : [];
    APP.setPrayerSchedule(name, JSON.stringify(dates));
  });
}
