// The current coupon of an agency's TBAs on a day: the coupon at which the price is 100, worked out from the TBA prices. The same SQL as current-coupon-sql
// (financial_data.lsp), which says how it is worked out; the instruments are current-coupon-UMBS, -GNMA and so on, with the terms 30Y and 15Y.

import { bumpVersion } from "../store.js";
import { startDay } from "./series.js";

const CURRENT_COUPON_SQL = `
  WITH month_trades AS (
     SELECT date, agency, product, settlement_month, SUM(trades) AS total
     FROM tba_prices WHERE date >= ?1 GROUP BY date, agency, product, settlement_month),
   busiest AS (
     SELECT date, agency, product, settlement_month,
            ROW_NUMBER() OVER (PARTITION BY date, agency, product ORDER BY total DESC, settlement_month) AS place
     FROM month_trades),
   traded AS MATERIALIZED (
     SELECT p.date, p.agency, p.product, p.coupon, p.coupon_rate, p.weighted_average_price AS price
     FROM tba_prices p JOIN busiest b ON p.date = b.date AND p.agency = b.agency AND p.product = b.product
                                      AND p.settlement_month = b.settlement_month AND b.place = 1),
   single AS MATERIALIZED (SELECT * FROM traded WHERE coupon NOT LIKE '<%' AND coupon NOT LIKE '>%'),
   estimates AS (
     SELECT low.date, low.agency, low.product, 1 AS source,
            low.coupon_rate + (100 - low.price) / (high.price - low.price) * 0.5 AS current_coupon
     FROM single low JOIN single high ON low.date = high.date AND low.agency = high.agency AND low.product = high.product
                                      AND high.coupon_rate = low.coupon_rate + 0.5
     WHERE low.price < 100 AND high.price >= 100
     UNION ALL
     SELECT last.date, last.agency, last.product, 2,
            last.coupon_rate + (100 - last.price) / (last.price - before.price) * 0.5
     FROM single last JOIN single before ON last.date = before.date AND last.agency = before.agency AND last.product = before.product
                                         AND before.coupon_rate = last.coupon_rate - 0.5
          JOIN traded above ON last.date = above.date AND last.agency = above.agency AND last.product = above.product
                            AND above.coupon LIKE '>%' AND above.coupon_rate = last.coupon_rate
     WHERE last.price < 100 AND above.price >= 100 AND (100 - last.price) / (last.price - before.price) <= 1
     UNION ALL
     SELECT first.date, first.agency, first.product, 2,
            first.coupon_rate - (first.price - 100) / (after.price - first.price) * 0.5
     FROM single first JOIN single after ON first.date = after.date AND first.agency = after.agency AND first.product = after.product
                                         AND after.coupon_rate = first.coupon_rate + 0.5
          JOIN traded below ON first.date = below.date AND first.agency = below.agency AND first.product = below.product
                            AND below.coupon LIKE '<%' AND below.coupon_rate = first.coupon_rate - 0.5
     WHERE first.price >= 100 AND below.price < 100 AND (first.price - 100) / (after.price - first.price) <= 1),
   chosen AS (
     SELECT *, ROW_NUMBER() OVER (PARTITION BY date, agency, product ORDER BY source, current_coupon) AS place FROM estimates)
   SELECT date, 'current-coupon-' || REPLACE(agency, '/', '-') AS instrument, SUBSTR(product, -3) AS term, current_coupon AS value
   FROM chosen WHERE place = 1 ORDER BY date, instrument, term`;

export const CURRENT_COUPON_SELECT = CURRENT_COUPON_SQL;

export async function updateCurrentCoupons(env, today) {
  const from = await startDay(env.DB, "current-coupon-%", today);
  const found = await env.DB.prepare(CURRENT_COUPON_SQL).bind(from).all();
  if (found.results.length > 0) {
    await env.DB.batch([
      env.DB.prepare("DELETE FROM time_series WHERE instrument LIKE 'current-coupon-%' AND date >= ?1").bind(from),
      env.DB.prepare(`INSERT OR REPLACE INTO time_series (date, instrument, term, value) ${CURRENT_COUPON_SQL}`).bind(from),
      bumpVersion(env.DB),
    ]);
  }
  return `${found.results.length} coupons from ${from}`;
}
