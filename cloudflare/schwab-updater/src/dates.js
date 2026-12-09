// Days and periods, as the Lisp library (industry_returns.lsp) has them. A day is text, YYYY-MM-DD. A period is named by its first day:
// the Monday of a week, or the first of a month.

import { DAYS_IN_WEEK, MARKET_TIME_ZONE, MILLISECONDS_PER_SECOND, MONDAY, SECONDS_PER_DAY } from "./config.js";

const MILLISECONDS_PER_DAY = SECONDS_PER_DAY * MILLISECONDS_PER_SECOND;
const MONTHS_IN_YEAR = 12;

function toDate(day) {
  return new Date(day + "T00:00:00Z");
}

function toDay(date) {
  return date.toISOString().slice(0, 10);
}

function daysInMonth(year, monthIndex) {
  return new Date(Date.UTC(year, monthIndex + 1, 0)).getUTCDate();
}

/** Today's date in New York, where the market is (the computer the Lisp job runs on is there too). */
export function marketToday(now = new Date()) {
  return now.toLocaleDateString("en-CA", { timeZone: MARKET_TIME_ZONE });
}

export function addDays(day, days) {
  return toDay(new Date(toDate(day).getTime() + days * MILLISECONDS_PER_DAY));
}

/** The same day of the month, months later (or earlier, if negative), but no later than the month's last day. */
export function addMonths(day, months) {
  const date = toDate(day);
  const monthNumber = date.getUTCFullYear() * MONTHS_IN_YEAR + date.getUTCMonth() + months;
  const year = Math.floor(monthNumber / MONTHS_IN_YEAR);
  const monthIndex = monthNumber - year * MONTHS_IN_YEAR;
  const dayOfMonth = Math.min(date.getUTCDate(), daysInMonth(year, monthIndex));
  return toDay(new Date(Date.UTC(year, monthIndex, dayOfMonth)));
}

export function addYears(day, years) {
  return addMonths(day, years * MONTHS_IN_YEAR);
}

/** The first day of the period the day is in: its week's Monday, or the first of its month. */
export function periodOf(frequency, day) {
  if (frequency === "weekly") {
    const daysSinceMonday = (toDate(day).getUTCDay() - MONDAY + DAYS_IN_WEEK) % DAYS_IN_WEEK;
    return addDays(day, -daysSinceMonday);
  }
  return day.slice(0, "YYYY-MM".length) + "-01";
}

/** The first day of the last whole period before the one the day is in. */
export function lastWholePeriod(frequency, day) {
  const thisPeriod = periodOf(frequency, day);
  return frequency === "weekly" ? addDays(thisPeriod, -DAYS_IN_WEEK) : addMonths(thisPeriod, -1);
}

/** The first day of the period whose close comes before the first return: some years before the last period. */
export function firstPeriod(frequency, lastPeriod, years) {
  return periodOf(frequency, addYears(lastPeriod, -years));
}

export function endOfPeriod(frequency, firstDay) {
  return frequency === "weekly" ? addDays(firstDay, DAYS_IN_WEEK - 1) : addDays(addMonths(firstDay, 1), -1);
}

/** The first day of the period after the one that starts on firstDay. */
export function nextPeriod(frequency, firstDay) {
  return addDays(endOfPeriod(frequency, firstDay), 1);
}

/** The milliseconds since 1970 of the start of a day (UTC), as Schwab's price history takes them. */
export function milliseconds(day) {
  return toDate(day).getTime();
}

/** The day (UTC) of a time in milliseconds since 1970: how Schwab's candles are dated. */
export function dayOfMilliseconds(time) {
  return toDay(new Date(time));
}
